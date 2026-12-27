# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Callable, Mapping
from typing import ClassVar

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer
from vibey.domain.engine.models.machine_load import MachineLoad
from vibey.domain.engine.services._fields import _Fields
from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
    TestHarnessCodecInterface,
)
from vibey.domain.engine.services.interfaces.test_run_record_codec_interface import (
    TestRunRecordCodecInterface,
)
from vibey.domain.engine.services.test_run_record import TestRunRecord

type TestRunValue = TestRunRecord | DeadLetter | DeadLetterAnswer


class TestRunRecordCodec(TestRunRecordCodecInterface):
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
                "schema": TestRunRecord.DEAD_LETTER_SCHEMA,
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
            "schema": TestRunRecord.ANSWER_SCHEMA,
            "run_id": str(value.run_id),
            "answered_by": value.answered_by,
            "answered_at": value.answered_at.isoformat(),
            "requeued_request_id": str(value.requeued_request_id),
        }

    def to_bytes(self, value: TestRunValue) -> bytes:
        return json.dumps(self.encode(value), sort_keys=True).encode("utf-8")

    def _encode_record(self, record: TestRunRecord) -> dict[str, object]:
        return {
            "schema": TestRunRecord.RECORD_SCHEMA,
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
            TestRunRecord.RECORD_SCHEMA: self._decode_record,
            TestRunRecord.DEAD_LETTER_SCHEMA: self._decode_dead_letter,
            TestRunRecord.ANSWER_SCHEMA: self._decode_answer,
        }
        read = readers.get(schema) if isinstance(schema, str) else None
        if read is None:
            raise MalformedTestHarnessMessage(f"unknown schema: {schema!r}")
        try:
            return read(raw)
        except ValueError as exc:  # a constructor refused what the keys and types allowed
            raise MalformedTestHarnessMessage(str(exc)) from exc

    def _decode_record(self, raw: Mapping[str, object]) -> TestRunRecord:
        fields = _Fields(raw, TestRunRecord._record_keys(), "record")
        self._schema(fields, TestRunRecord.RECORD_SCHEMA)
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
        fields = _Fields(raw, TestRunRecord._dead_letter_keys(), "dead letter")
        self._schema(fields, TestRunRecord.DEAD_LETTER_SCHEMA)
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
        fields = _Fields(raw, TestRunRecord._answer_keys(), "dead letter answer")
        self._schema(fields, TestRunRecord.ANSWER_SCHEMA)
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
        fields = _Fields(raw, TestRunRecord._LOAD_KEYS, name)
        count = fields.raw("cpu_count")
        return MachineLoad(
            load1=fields.number("load1"),
            load5=fields.number("load5"),
            load15=fields.number("load15"),
            cpu_count=None if count is None else fields.integer("cpu_count"),
        )
