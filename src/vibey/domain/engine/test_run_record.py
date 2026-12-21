# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Test-run records, dead letters and their answers, with a strict codec (ADR-0045 section 9,
sub-doctrine 8.e, issue #447).

8.e: a run that crashes the harness, exceeds its bound or cannot be executed "is moved to a
dead-letter queue with its evidence, where a human or a repair lane can see it -- it is never retried
forever and never silently dropped".

A record is mutable only while it is running. Once terminal it is never rewritten, and an answer to a
dead letter is a separate object, never an edit: the discipline the ledger keeps, although these
records are not the ledger. A dead letter never carries a raw pass-through value: names and digests
only (ADR-0045, "Security impact").

Pure: no I/O. Storing records is the infrastructure's job.
"""

import dataclasses
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar, Final, Self
from uuid import UUID

from vibey.domain.engine.interfaces.test_harness_protocol_interface import TestHarnessCodecInterface
from vibey.domain.engine.interfaces.test_run_record_interface import TestRunRecordCodecInterface
from vibey.domain.engine.test_harness import (
    MachineLoad,
    TestEnvironment,
    TestOutcome,
    TestSelection,
)
from vibey.domain.engine.test_harness_protocol import (
    TEST_HARNESS_CODEC,
    GateReport,
    MalformedTestHarnessMessage,
    TestRunRequest,
)
from vibey.domain.engine.test_reuse import RecordedAttempt

RECORD_SCHEMA: Final = "vibey.test.record/1"
DEAD_LETTER_SCHEMA: Final = "vibey.test.dead_letter/1"
ANSWER_SCHEMA: Final = "vibey.test.dead_letter_answer/1"


def _aware(moment: datetime, name: str) -> None:
    if moment.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class TestRunRecord:
    """One attempt at running a key: written when it starts, finished once, never rewritten."""

    __test__: ClassVar[bool] = False

    run_id: UUID
    request_id: UUID
    key: str
    attempt: int
    """0 means "not yet numbered": the store assigns it."""
    cwd: str
    selection: TestSelection
    environment: TestEnvironment
    requester: str
    instance: str
    pid: int
    delivery_count: int
    started_at: datetime
    tree_before: str
    load_before: MachineLoad | None
    log_path: str
    outcome: TestOutcome | None = None
    exit_code: int | None = None
    timed_out: bool = False
    reusable: bool = False
    tree_after: str | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    load_after: MachineLoad | None = None
    output_tail: str = ""
    gate_reports: tuple[GateReport, ...] = ()
    detail: str = ""
    coverage_data: str | None = None

    def __post_init__(self) -> None:
        if self.attempt < 0:
            raise ValueError(f"attempt must be at least 0, got {self.attempt!r}")
        _aware(self.started_at, "started_at")
        if self.outcome is None:
            if self.finished_at is not None or self.reusable:
                raise ValueError("a running record has no finished_at and is not reusable")
            return
        if self.finished_at is None:
            raise ValueError("a terminal record needs finished_at")
        _aware(self.finished_at, "finished_at")
        if self.finished_at < self.started_at:
            raise ValueError("finished_at must not be before started_at")
        if self.reusable and not (
            self.outcome.is_reusable()
            and self.tree_after == self.tree_before
            and self.selection.reusable
        ):
            raise ValueError(
                "reusable needs a passed or failed outcome, an unchanged tree and a reusable selection"
            )

    def finish(
        self,
        *,
        outcome: TestOutcome,
        exit_code: int | None,
        timed_out: bool,
        tree_after: str | None,
        finished_at: datetime,
        duration_seconds: float | None,
        load_after: MachineLoad | None,
        output_tail: str,
        gate_reports: tuple[GateReport, ...],
        detail: str,
        coverage_data: str | None,
    ) -> Self:
        """The finished copy. Reusable only if the run gave an answer on the tree it started on."""
        if self.outcome is not None:
            raise ValueError("a terminal test-run record is never rewritten")
        return dataclasses.replace(
            self,
            outcome=outcome,
            exit_code=exit_code,
            timed_out=timed_out,
            reusable=outcome.is_reusable()
            and tree_after == self.tree_before
            and self.selection.reusable,
            tree_after=tree_after,
            finished_at=finished_at,
            duration_seconds=duration_seconds,
            load_after=load_after,
            output_tail=output_tail,
            gate_reports=gate_reports,
            detail=detail,
            coverage_data=coverage_data,
        )

    def as_attempt(self, *, answered: bool = False) -> RecordedAttempt:
        """The record as the reuse policy sees it."""
        return RecordedAttempt(
            str(self.run_id),
            self.attempt,
            self.outcome,
            self.finished_at,
            self.reusable,
            answered,
        )


@dataclass(frozen=True, slots=True)
class DeadLetter:
    """A run that could not give an answer, with its evidence. Names of variables, never values."""

    run_id: UUID
    request_id: UUID
    cwd: str
    selection: TestSelection
    env_names: tuple[str, ...]
    requester: str
    outcome: TestOutcome
    reason: str
    record: TestRunRecord | None
    dead_lettered_at: datetime

    def __post_init__(self) -> None:
        if not self.outcome.is_dead_letter():
            raise ValueError(f"{self.outcome.value} is not a dead-letter outcome")
        if not self.reason:
            raise ValueError("reason must not be empty")
        _aware(self.dead_lettered_at, "dead_lettered_at")

    @classmethod
    def from_request(
        cls,
        request: TestRunRequest,
        *,
        run_id: UUID,
        outcome: TestOutcome,
        reason: str,
        record: TestRunRecord | None,
        at: datetime,
    ) -> Self:
        return cls(
            run_id=run_id,
            request_id=request.request_id,
            cwd=request.cwd,
            selection=request.selection,
            env_names=tuple(name for name, _ in request.env),
            requester=request.requester,
            outcome=outcome,
            reason=reason,
            record=record,
            dead_lettered_at=at,
        )


@dataclass(frozen=True, slots=True)
class DeadLetterAnswer:
    """Someone dealt with a dead letter by requeueing it. A separate object, never an edit."""

    run_id: UUID
    answered_by: str
    answered_at: datetime
    requeued_request_id: UUID

    def __post_init__(self) -> None:
        _aware(self.answered_at, "answered_at")


type TestRunValue = TestRunRecord | DeadLetter | DeadLetterAnswer

_LOAD_KEYS: Final = frozenset({"load1", "load5", "load15", "cpu_count"})
_RECORD_KEYS: Final = frozenset({"schema"} | {f.name for f in dataclasses.fields(TestRunRecord)})
_DEAD_LETTER_KEYS: Final = frozenset({"schema"} | {f.name for f in dataclasses.fields(DeadLetter)})
_ANSWER_KEYS: Final = frozenset({"schema"} | {f.name for f in dataclasses.fields(DeadLetterAnswer)})


class _Fields:
    """One JSON object with exactly the keys a schema names, read with typed accessors.

    Private to this module on purpose: the message codec (`test_harness_protocol`) keeps its
    primitive readers private and publishes only the selection, environment and gate-report helpers,
    which this module composes. The few scalar readers below are the same strictness (a bool is never
    an int, an extra key is refused) and would move to a shared home when a third codec needs them.
    """

    def __init__(self, raw: object, keys: frozenset[str], name: str) -> None:
        if not isinstance(raw, Mapping):
            raise MalformedTestHarnessMessage(f"{name} must be a JSON object")
        missing = keys - raw.keys()
        if missing:
            raise MalformedTestHarnessMessage(
                f"{name}: missing key(s): {', '.join(sorted(missing))}"
            )
        extra = raw.keys() - keys
        if extra:
            raise MalformedTestHarnessMessage(f"{name}: unknown key(s): {', '.join(sorted(extra))}")
        self._table: Mapping[str, object] = raw

    def raw(self, key: str) -> object:
        return self._table[key]

    def text(self, key: str) -> str:
        value = self._table[key]
        if not isinstance(value, str):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a string, not {type(value).__name__}"
            )
        return value

    def integer(self, key: str) -> int:
        value = self._table[key]
        # bool is an int subclass; `true` is not a pid.
        if isinstance(value, bool) or not isinstance(value, int):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be an integer, not {type(value).__name__}"
            )
        return value

    def number(self, key: str) -> float:
        value = self._table[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a number, not {type(value).__name__}"
            )
        return float(value)

    def flag(self, key: str) -> bool:
        value = self._table[key]
        if not isinstance(value, bool):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a boolean, not {type(value).__name__}"
            )
        return value

    def items(self, key: str) -> list[object]:
        value = self._table[key]
        if not isinstance(value, list):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list, not {type(value).__name__}")
        return value

    def strings(self, key: str) -> tuple[str, ...]:
        items = self.items(key)
        if not all(isinstance(item, str) for item in items):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list of strings")
        return tuple(str(item) for item in items)

    def uuid(self, key: str) -> UUID:
        text = self.text(key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not a UUID: {text!r}") from exc

    def instant(self, key: str) -> datetime:
        text = self.text(key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not an ISO 8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise MalformedTestHarnessMessage(f"{key!r} must be timezone-aware: {text!r}")
        return moment

    def outcome(self, key: str) -> TestOutcome:
        text = self.text(key)
        try:
            return TestOutcome(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not a TestOutcome: {text!r}") from exc

    def optional[T](self, key: str, read: Callable[[str], T]) -> T | None:
        return None if self._table[key] is None else read(key)


class TestRunRecordCodec:
    """Writes and strictly reads records, dead letters and their answers. Stateless but for the
    message codec it composes: nested selections, environments and gate reports go through that
    codec's public helpers, so there is one reader of each."""

    __test__: ClassVar[bool] = False

    def __init__(self, messages: TestHarnessCodecInterface) -> None:
        self._messages = messages

    # -- writing ---------------------------------------------------------------------------

    def encode(self, value: TestRunValue) -> dict[str, object]:
        if isinstance(value, TestRunRecord):
            return self._encode_record(value)
        if isinstance(value, DeadLetter):
            return {
                "schema": DEAD_LETTER_SCHEMA,
                "run_id": str(value.run_id),
                "request_id": str(value.request_id),
                "cwd": value.cwd,
                "selection": self._messages.encode_selection(value.selection),
                "env_names": list(value.env_names),
                "requester": value.requester,
                "outcome": value.outcome.value,
                "reason": value.reason,
                "record": None if value.record is None else self._encode_record(value.record),
                "dead_lettered_at": value.dead_lettered_at.isoformat(),
            }
        return {
            "schema": ANSWER_SCHEMA,
            "run_id": str(value.run_id),
            "answered_by": value.answered_by,
            "answered_at": value.answered_at.isoformat(),
            "requeued_request_id": str(value.requeued_request_id),
        }

    def to_bytes(self, value: TestRunValue) -> bytes:
        return json.dumps(self.encode(value), sort_keys=True).encode("utf-8")

    def _encode_record(self, record: TestRunRecord) -> dict[str, object]:
        return {
            "schema": RECORD_SCHEMA,
            "run_id": str(record.run_id),
            "request_id": str(record.request_id),
            "key": record.key,
            "attempt": record.attempt,
            "cwd": record.cwd,
            "selection": self._messages.encode_selection(record.selection),
            "environment": self._messages.encode_environment(record.environment),
            "requester": record.requester,
            "instance": record.instance,
            "pid": record.pid,
            "delivery_count": record.delivery_count,
            "started_at": record.started_at.isoformat(),
            "tree_before": record.tree_before,
            "load_before": self._encode_load(record.load_before),
            "log_path": record.log_path,
            "outcome": None if record.outcome is None else record.outcome.value,
            "exit_code": record.exit_code,
            "timed_out": record.timed_out,
            "reusable": record.reusable,
            "tree_after": record.tree_after,
            "finished_at": None if record.finished_at is None else record.finished_at.isoformat(),
            "duration_seconds": record.duration_seconds,
            "load_after": self._encode_load(record.load_after),
            "output_tail": record.output_tail,
            "gate_reports": [self._messages.encode_gate_report(r) for r in record.gate_reports],
            "detail": record.detail,
            "coverage_data": record.coverage_data,
        }

    @staticmethod
    def _encode_load(load: MachineLoad | None) -> dict[str, object] | None:
        if load is None:
            return None
        return {
            "load1": load.load1,
            "load5": load.load5,
            "load15": load.load15,
            "cpu_count": load.cpu_count,
        }

    # -- reading ---------------------------------------------------------------------------

    def from_bytes(self, data: bytes) -> TestRunValue:
        try:
            raw = json.loads(data.decode("utf-8"))
        except ValueError as exc:  # invalid UTF-8 and invalid JSON are both ValueErrors
            raise MalformedTestHarnessMessage(f"not valid UTF-8 JSON: {exc}") from exc
        if not isinstance(raw, Mapping):
            raise MalformedTestHarnessMessage("message must be a JSON object")
        return self.decode(raw)

    def decode(self, raw: Mapping[str, object]) -> TestRunValue:
        schema = raw.get("schema")
        readers: dict[str, Callable[[Mapping[str, object]], TestRunValue]] = {
            RECORD_SCHEMA: self._decode_record,
            DEAD_LETTER_SCHEMA: self._decode_dead_letter,
            ANSWER_SCHEMA: self._decode_answer,
        }
        read = readers.get(schema) if isinstance(schema, str) else None
        if read is None:
            raise MalformedTestHarnessMessage(f"unknown schema: {schema!r}")
        try:
            return read(raw)
        except ValueError as exc:  # a constructor refused what the keys and types allowed
            raise MalformedTestHarnessMessage(str(exc)) from exc

    def _decode_record(self, raw: Mapping[str, object]) -> TestRunRecord:
        fields = _Fields(raw, _RECORD_KEYS, "record")
        self._schema(fields, RECORD_SCHEMA)
        return TestRunRecord(
            run_id=fields.uuid("run_id"),
            request_id=fields.uuid("request_id"),
            key=fields.text("key"),
            attempt=fields.integer("attempt"),
            cwd=fields.text("cwd"),
            selection=self._messages.decode_selection(fields.raw("selection")),
            environment=self._messages.decode_environment(fields.raw("environment")),
            requester=fields.text("requester"),
            instance=fields.text("instance"),
            pid=fields.integer("pid"),
            delivery_count=fields.integer("delivery_count"),
            started_at=fields.instant("started_at"),
            tree_before=fields.text("tree_before"),
            load_before=self._decode_load(fields.raw("load_before"), "load_before"),
            log_path=fields.text("log_path"),
            outcome=fields.optional("outcome", fields.outcome),
            exit_code=fields.optional("exit_code", fields.integer),
            timed_out=fields.flag("timed_out"),
            reusable=fields.flag("reusable"),
            tree_after=fields.optional("tree_after", fields.text),
            finished_at=fields.optional("finished_at", fields.instant),
            duration_seconds=fields.optional("duration_seconds", fields.number),
            load_after=self._decode_load(fields.raw("load_after"), "load_after"),
            output_tail=fields.text("output_tail"),
            gate_reports=tuple(
                self._messages.decode_gate_report(item) for item in fields.items("gate_reports")
            ),
            detail=fields.text("detail"),
            coverage_data=fields.optional("coverage_data", fields.text),
        )

    def _decode_dead_letter(self, raw: Mapping[str, object]) -> DeadLetter:
        fields = _Fields(raw, _DEAD_LETTER_KEYS, "dead letter")
        self._schema(fields, DEAD_LETTER_SCHEMA)
        nested = fields.raw("record")
        return DeadLetter(
            run_id=fields.uuid("run_id"),
            request_id=fields.uuid("request_id"),
            cwd=fields.text("cwd"),
            selection=self._messages.decode_selection(fields.raw("selection")),
            env_names=fields.strings("env_names"),
            requester=fields.text("requester"),
            outcome=fields.outcome("outcome"),
            reason=fields.text("reason"),
            record=None if nested is None else self._nested_record(nested),
            dead_lettered_at=fields.instant("dead_lettered_at"),
        )

    def _decode_answer(self, raw: Mapping[str, object]) -> DeadLetterAnswer:
        fields = _Fields(raw, _ANSWER_KEYS, "dead letter answer")
        self._schema(fields, ANSWER_SCHEMA)
        return DeadLetterAnswer(
            run_id=fields.uuid("run_id"),
            answered_by=fields.text("answered_by"),
            answered_at=fields.instant("answered_at"),
            requeued_request_id=fields.uuid("requeued_request_id"),
        )

    def _nested_record(self, raw: object) -> TestRunRecord:
        if not isinstance(raw, Mapping):
            raise MalformedTestHarnessMessage("record must be a JSON object")
        return self._decode_record(raw)

    @staticmethod
    def _schema(fields: _Fields, expected: str) -> None:
        if fields.text("schema") != expected:
            raise MalformedTestHarnessMessage(f"unknown schema: {fields.raw('schema')!r}")

    @staticmethod
    def _decode_load(raw: object, name: str) -> MachineLoad | None:
        if raw is None:
            return None
        fields = _Fields(raw, _LOAD_KEYS, name)
        count = fields.raw("cpu_count")
        return MachineLoad(
            load1=fields.number("load1"),
            load5=fields.number("load5"),
            load15=fields.number("load15"),
            cpu_count=None if count is None else fields.integer("cpu_count"),
        )


TEST_RUN_RECORD_CODEC: Final[TestRunRecordCodecInterface] = TestRunRecordCodec(TEST_HARNESS_CODEC)
"""The record codec over the shared message codec."""
