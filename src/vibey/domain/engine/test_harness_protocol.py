# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test harness's request and answer messages, and their strict codec (ADR-0045 sections 4 and
12, sub-doctrine 8.e, issue #446).

A test-run request crosses a process boundary in both harness backends: as a file handed to a
detached supervisor (`local`) and as an AMQP message (`rabbitmq`). The answer comes back the same
way. Like ADR-0044's run protocol the messages are pure, versioned and strictly decoded: an unknown
key is refused rather than guessed at, so nothing can smuggle a field in.

The raw values of the pass-through variables travel in the request, because the child needs them. The
request also proves its own digests: `environment.env` must be the digests of those values.

Pure: no I/O. "Absolute" is a string check, since `domain/` may not import `pathlib`.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import ClassVar, Final
from uuid import UUID

from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.interfaces.test_harness_protocol_interface import TestHarnessCodecInterface
from vibey.domain.engine.test_harness import (
    CoverageGate,
    TestEnvironment,
    TestOutcome,
    TestSelection,
    ValueDigest,
)

REQUEST_SCHEMA: Final = "vibey.test.request/1"
RESULT_SCHEMA: Final = "vibey.test.result/1"


class MalformedTestHarnessMessage(VibeyError):
    """A test harness message that is not one: bytes, JSON or a field the schema refuses."""


class AnswerStatus(StrEnum):
    """How a request was answered."""

    EXECUTED = "executed"
    REUSED = "reused"
    PARKED = "parked"
    SATURATED = "saturated"
    STILL_RUNNING = "still_running"


def _aware(moment: datetime, name: str) -> None:
    if moment.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class GateReport:
    """What one coverage gate said."""

    include: str
    fail_under: int
    passed: bool
    exit_code: int
    output: str


@dataclass(frozen=True, slots=True)
class TestRunRequest:
    """Please run this selection in this environment, and answer."""

    __test__: ClassVar[bool] = False

    request_id: UUID
    cwd: str
    selection: TestSelection
    environment: TestEnvironment
    env: tuple[tuple[str, str], ...]
    fresh: bool
    grant: bool
    requested_at: datetime
    start_by: datetime
    requester: str

    def __post_init__(self) -> None:
        if not self.cwd.startswith("/"):
            raise ValueError(f"cwd must be an absolute path, got {self.cwd!r}")
        names = [name for name, _ in self.env]
        if any(later <= earlier for earlier, later in zip(names, names[1:], strict=False)):
            raise ValueError("env names must be strictly increasing: sorted and unique")
        _aware(self.requested_at, "requested_at")
        _aware(self.start_by, "start_by")
        if self.start_by < self.requested_at:
            raise ValueError("start_by must not be before requested_at")
        if not self.requester:
            raise ValueError("requester must not be empty")
        if self.environment.env != tuple((n, ValueDigest.of(v)) for n, v in self.env):
            raise ValueError("the environment's digests do not match the request's values")


@dataclass(frozen=True, slots=True)
class TestRunResult:
    """The answer to a request."""

    __test__: ClassVar[bool] = False

    request_id: UUID
    status: AnswerStatus
    backend: str
    run_id: UUID | None
    key: str | None
    outcome: TestOutcome | None
    exit_code: int | None
    flaky: bool
    flaky_runs: tuple[str, ...]
    recorded_at: datetime | None
    tested_tree: str | None
    output_tail: str
    gate_reports: tuple[GateReport, ...]
    detail: str
    log_path: str | None

    def __post_init__(self) -> None:
        if not self.backend:
            raise ValueError("backend must not be empty")
        if self.recorded_at is not None:
            _aware(self.recorded_at, "recorded_at")
        answered = self.status in (AnswerStatus.EXECUTED, AnswerStatus.REUSED)
        if answered and (self.run_id is None or self.key is None or self.outcome is None):
            raise ValueError(f"{self.status.value} needs run_id, key and outcome")
        if self.status is AnswerStatus.PARKED and self.run_id is None:
            raise ValueError("parked needs run_id")
        unfinished = self.status in (AnswerStatus.SATURATED, AnswerStatus.STILL_RUNNING)
        if unfinished and self.outcome is not None:
            raise ValueError(f"{self.status.value} has no outcome")


type TestHarnessMessage = TestRunRequest | TestRunResult

_REQUEST_KEYS: Final = frozenset(
    {
        "schema",
        "request_id",
        "cwd",
        "selection",
        "environment",
        "env",
        "fresh",
        "grant",
        "requested_at",
        "start_by",
        "requester",
    }
)
_RESULT_KEYS: Final = frozenset(
    {
        "schema",
        "request_id",
        "status",
        "backend",
        "run_id",
        "key",
        "outcome",
        "exit_code",
        "flaky",
        "flaky_runs",
        "recorded_at",
        "tested_tree",
        "output_tail",
        "gate_reports",
        "detail",
        "log_path",
    }
)
_SELECTION_KEYS: Final = frozenset({"command", "argv", "gates"})
_GATE_KEYS: Final = frozenset({"include", "fail_under"})
_ENVIRONMENT_KEYS: Final = frozenset({"python", "distributions", "database", "env"})
_GATE_REPORT_KEYS: Final = frozenset({"include", "fail_under", "passed", "exit_code", "output"})


class TestHarnessCodec:
    """Writes and strictly reads the harness's request and result messages. Stateless.

    The selection, environment and gate-report helpers are public because the record codec reuses
    them (harness-T04).
    """

    __test__: ClassVar[bool] = False

    # -- writing ---------------------------------------------------------------------------

    def encode(self, message: TestHarnessMessage) -> dict[str, object]:
        if isinstance(message, TestRunRequest):
            return {
                "schema": REQUEST_SCHEMA,
                "request_id": str(message.request_id),
                "cwd": message.cwd,
                "selection": self.encode_selection(message.selection),
                "environment": self.encode_environment(message.environment),
                "env": [[name, value] for name, value in message.env],
                "fresh": message.fresh,
                "grant": message.grant,
                "requested_at": message.requested_at.isoformat(),
                "start_by": message.start_by.isoformat(),
                "requester": message.requester,
            }
        return {
            "schema": RESULT_SCHEMA,
            "request_id": str(message.request_id),
            "status": message.status.value,
            "backend": message.backend,
            "run_id": None if message.run_id is None else str(message.run_id),
            "key": message.key,
            "outcome": None if message.outcome is None else message.outcome.value,
            "exit_code": message.exit_code,
            "flaky": message.flaky,
            "flaky_runs": list(message.flaky_runs),
            "recorded_at": None if message.recorded_at is None else message.recorded_at.isoformat(),
            "tested_tree": message.tested_tree,
            "output_tail": message.output_tail,
            "gate_reports": [self.encode_gate_report(report) for report in message.gate_reports],
            "detail": message.detail,
            "log_path": message.log_path,
        }

    def to_bytes(self, message: TestHarnessMessage) -> bytes:
        return json.dumps(self.encode(message), sort_keys=True).encode("utf-8")

    def encode_selection(self, selection: TestSelection) -> dict[str, object]:
        return {
            "command": list(selection.command),
            "argv": list(selection.argv),
            "gates": [
                {"include": gate.include, "fail_under": gate.fail_under} for gate in selection.gates
            ],
        }

    def encode_environment(self, environment: TestEnvironment) -> dict[str, object]:
        return {
            "python": environment.python,
            "distributions": environment.distributions,
            "database": environment.database,
            "env": [[name, digest] for name, digest in environment.env],
        }

    def encode_gate_report(self, report: GateReport) -> dict[str, object]:
        return {
            "include": report.include,
            "fail_under": report.fail_under,
            "passed": report.passed,
            "exit_code": report.exit_code,
            "output": report.output,
        }

    # -- reading ---------------------------------------------------------------------------

    def from_bytes(self, data: bytes) -> TestHarnessMessage:
        try:
            raw = json.loads(data.decode("utf-8"))
        except ValueError as exc:  # invalid UTF-8 and invalid JSON are both ValueErrors
            raise MalformedTestHarnessMessage(f"not valid UTF-8 JSON: {exc}") from exc
        return self.decode(self._table(raw, "message"))

    def decode(self, raw: Mapping[str, object]) -> TestHarnessMessage:
        if "schema" not in raw:
            raise MalformedTestHarnessMessage("missing key(s): schema")
        schema = raw["schema"]
        if schema == REQUEST_SCHEMA:
            return self._build(lambda: self._request(raw))
        if schema == RESULT_SCHEMA:
            return self._build(lambda: self._result(raw))
        raise MalformedTestHarnessMessage(f"unknown schema: {schema!r}")

    def decode_selection(self, raw: object) -> TestSelection:
        return self._build(lambda: self._selection(raw))

    def decode_environment(self, raw: object) -> TestEnvironment:
        return self._build(lambda: self._environment(raw))

    def decode_gate_report(self, raw: object) -> GateReport:
        return self._build(lambda: self._gate_report(raw))

    def _request(self, raw: Mapping[str, object]) -> TestRunRequest:
        table = self._exact(raw, _REQUEST_KEYS, "request")
        return TestRunRequest(
            request_id=self._uuid(table, "request_id"),
            cwd=self._text(table, "cwd"),
            selection=self._selection(table["selection"]),
            environment=self._environment(table["environment"]),
            env=self._pairs(table, "env"),
            fresh=self._flag(table, "fresh"),
            grant=self._flag(table, "grant"),
            requested_at=self._instant(table, "requested_at"),
            start_by=self._instant(table, "start_by"),
            requester=self._text(table, "requester"),
        )

    def _result(self, raw: Mapping[str, object]) -> TestRunResult:
        table = self._exact(raw, _RESULT_KEYS, "result")
        reports = self._list(table, "gate_reports")
        return TestRunResult(
            request_id=self._uuid(table, "request_id"),
            status=self._member(table, "status", AnswerStatus),
            backend=self._text(table, "backend"),
            run_id=self._optional(table, "run_id", self._uuid),
            key=self._optional(table, "key", self._text),
            outcome=self._optional(table, "outcome", lambda t, k: self._member(t, k, TestOutcome)),
            exit_code=self._optional(table, "exit_code", self._integer),
            flaky=self._flag(table, "flaky"),
            flaky_runs=self._strings(table, "flaky_runs"),
            recorded_at=self._optional(table, "recorded_at", self._instant),
            tested_tree=self._optional(table, "tested_tree", self._text),
            output_tail=self._text(table, "output_tail"),
            gate_reports=tuple(self._gate_report(item) for item in reports),
            detail=self._text(table, "detail"),
            log_path=self._optional(table, "log_path", self._text),
        )

    def _selection(self, raw: object) -> TestSelection:
        table = self._exact(self._table(raw, "selection"), _SELECTION_KEYS, "selection")
        gates = tuple(self._gate(item) for item in self._list(table, "gates"))
        return TestSelection(
            command=self._strings(table, "command"), argv=self._strings(table, "argv"), gates=gates
        )

    def _gate(self, raw: object) -> CoverageGate:
        table = self._exact(self._table(raw, "gate"), _GATE_KEYS, "gate")
        return CoverageGate(self._text(table, "include"), self._integer(table, "fail_under"))

    def _environment(self, raw: object) -> TestEnvironment:
        table = self._exact(self._table(raw, "environment"), _ENVIRONMENT_KEYS, "environment")
        return TestEnvironment(
            python=self._text(table, "python"),
            distributions=self._text(table, "distributions"),
            database=self._text(table, "database"),
            env=self._pairs(table, "env"),
        )

    def _gate_report(self, raw: object) -> GateReport:
        table = self._exact(self._table(raw, "gate report"), _GATE_REPORT_KEYS, "gate report")
        return GateReport(
            include=self._text(table, "include"),
            fail_under=self._integer(table, "fail_under"),
            passed=self._flag(table, "passed"),
            exit_code=self._integer(table, "exit_code"),
            output=self._text(table, "output"),
        )

    # -- typed access ----------------------------------------------------------------------

    @staticmethod
    def _build[T](make: Callable[[], T]) -> T:
        """Runs a decoder; a constructor's `ValueError` becomes the protocol's error, cause kept."""
        try:
            return make()
        except ValueError as exc:
            raise MalformedTestHarnessMessage(str(exc)) from exc

    @staticmethod
    def _table(value: object, name: str) -> Mapping[str, object]:
        if not isinstance(value, Mapping):
            raise MalformedTestHarnessMessage(f"{name} must be a JSON object")
        return value

    @staticmethod
    def _exact(
        table: Mapping[str, object], keys: frozenset[str], name: str
    ) -> Mapping[str, object]:
        missing = keys - table.keys()
        if missing:
            raise MalformedTestHarnessMessage(
                f"{name}: missing key(s): {', '.join(sorted(missing))}"
            )
        extra = table.keys() - keys
        if extra:
            raise MalformedTestHarnessMessage(f"{name}: unknown key(s): {', '.join(sorted(extra))}")
        return table

    @staticmethod
    def _text(table: Mapping[str, object], key: str) -> str:
        value = table[key]
        if not isinstance(value, str):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a string, not {type(value).__name__}"
            )
        return value

    @staticmethod
    def _integer(table: Mapping[str, object], key: str) -> int:
        value = table[key]
        # bool is an int subclass; `true` is not an exit code.
        if isinstance(value, bool) or not isinstance(value, int):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be an integer, not {type(value).__name__}"
            )
        return value

    @staticmethod
    def _flag(table: Mapping[str, object], key: str) -> bool:
        value = table[key]
        if not isinstance(value, bool):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a boolean, not {type(value).__name__}"
            )
        return value

    @staticmethod
    def _list(table: Mapping[str, object], key: str) -> list[object]:
        value = table[key]
        if not isinstance(value, list):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list, not {type(value).__name__}")
        return value

    def _strings(self, table: Mapping[str, object], key: str) -> tuple[str, ...]:
        items = self._list(table, key)
        if not all(isinstance(item, str) for item in items):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list of strings")
        return tuple(str(item) for item in items)

    def _pairs(self, table: Mapping[str, object], key: str) -> tuple[tuple[str, str], ...]:
        pairs: list[tuple[str, str]] = []
        for item in self._list(table, key):
            if not (
                isinstance(item, list)
                and len(item) == 2
                and isinstance(item[0], str)
                and isinstance(item[1], str)
            ):
                raise MalformedTestHarnessMessage(f"{key!r} must be a list of [name, value] pairs")
            pairs.append((item[0], item[1]))
        return tuple(pairs)

    def _uuid(self, table: Mapping[str, object], key: str) -> UUID:
        text = self._text(table, key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not a UUID: {text!r}") from exc

    def _instant(self, table: Mapping[str, object], key: str) -> datetime:
        text = self._text(table, key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not an ISO 8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise MalformedTestHarnessMessage(f"{key!r} must be timezone-aware: {text!r}")
        return moment

    def _member[E: StrEnum](self, table: Mapping[str, object], key: str, kind: type[E]) -> E:
        text = self._text(table, key)
        try:
            return kind(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(
                f"{key!r} is not a {kind.__name__}: {text!r}"
            ) from exc

    @staticmethod
    def _optional[T](
        table: Mapping[str, object], key: str, read: Callable[[Mapping[str, object], str], T]
    ) -> T | None:
        return None if table[key] is None else read(table, key)


TEST_HARNESS_CODEC: Final[TestHarnessCodecInterface] = TestHarnessCodec()
"""Stateless, so one instance serves every reader and writer."""
