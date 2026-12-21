# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Callable, Mapping
from datetime import datetime
from enum import StrEnum
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
    TestHarnessCodecInterface,
)

type TestHarnessMessage = TestRunRequest | TestRunResult


class TestHarnessCodec(TestHarnessCodecInterface):
    """Writes and strictly reads the harness's request and result messages. Stateless.

    The selection, environment and gate-report helpers are public because the record codec reuses
    them (harness-T04).
    """

    __test__: ClassVar[bool] = False

    # -- writing ---------------------------------------------------------------------------

    def encode(self, message: TestHarnessMessage) -> dict[str, object]:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        if isinstance(message, TestRunRequest):
            return {
                "schema": TestHarnessProtocol.REQUEST_SCHEMA,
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
            "schema": TestHarnessProtocol.RESULT_SCHEMA,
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
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        if "schema" not in raw:
            raise MalformedTestHarnessMessage("missing key(s): schema")
        schema = raw["schema"]
        if schema == TestHarnessProtocol.REQUEST_SCHEMA:
            return self._build(lambda: self._request(raw))
        if schema == TestHarnessProtocol.RESULT_SCHEMA:
            return self._build(lambda: self._result(raw))
        raise MalformedTestHarnessMessage(f"unknown schema: {schema!r}")

    def decode_selection(self, raw: object) -> TestSelection:
        return self._build(lambda: self._selection(raw))

    def decode_environment(self, raw: object) -> TestEnvironment:
        return self._build(lambda: self._environment(raw))

    def decode_gate_report(self, raw: object) -> GateReport:
        return self._build(lambda: self._gate_report(raw))

    def _request(self, raw: Mapping[str, object]) -> TestRunRequest:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(raw, TestHarnessProtocol._REQUEST_KEYS, "request")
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
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(raw, TestHarnessProtocol._RESULT_KEYS, "result")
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
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(
            self._table(raw, "selection"), TestHarnessProtocol._SELECTION_KEYS, "selection"
        )
        gates = tuple(self._gate(item) for item in self._list(table, "gates"))
        return TestSelection(
            command=self._strings(table, "command"), argv=self._strings(table, "argv"), gates=gates
        )

    def _gate(self, raw: object) -> CoverageGate:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(self._table(raw, "gate"), TestHarnessProtocol._GATE_KEYS, "gate")
        return CoverageGate(self._text(table, "include"), self._integer(table, "fail_under"))

    def _environment(self, raw: object) -> TestEnvironment:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(
            self._table(raw, "environment"), TestHarnessProtocol._ENVIRONMENT_KEYS, "environment"
        )
        return TestEnvironment(
            python=self._text(table, "python"),
            distributions=self._text(table, "distributions"),
            database=self._text(table, "database"),
            env=self._pairs(table, "env"),
        )

    def _gate_report(self, raw: object) -> GateReport:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        table = self._exact(
            self._table(raw, "gate report"), TestHarnessProtocol._GATE_REPORT_KEYS, "gate report"
        )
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
