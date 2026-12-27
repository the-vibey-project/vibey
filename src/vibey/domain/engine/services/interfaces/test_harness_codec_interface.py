# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the test harness's message codec.

Mirrors `vibey/domain/test_harness_protocol.py` (ADR-0016). Interfaces declare; they never consume.
The domain types are imported only under TYPE_CHECKING, never at run time.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.test_run_request import TestRunRequest
    from vibey.domain.engine.models.gate_report import GateReport
    from vibey.domain.engine.models.test_environment import TestEnvironment
    from vibey.domain.engine.models.test_run_result import TestRunResult
    from vibey.domain.engine.models.test_selection import TestSelection


@runtime_checkable
class TestHarnessCodecInterface(Protocol):
    """Writes and strictly reads the harness's request and result messages."""

    def encode(self, message: TestRunRequest | TestRunResult) -> dict[str, object]: ...

    def decode(self, raw: Mapping[str, object]) -> TestRunRequest | TestRunResult:
        """Dispatches on `schema`. Raises `MalformedTestHarnessMessage` for anything it refuses."""
        ...

    def to_bytes(self, message: TestRunRequest | TestRunResult) -> bytes: ...

    def from_bytes(self, data: bytes) -> TestRunRequest | TestRunResult: ...

    def encode_selection(self, selection: TestSelection) -> dict[str, object]: ...

    def decode_selection(self, raw: object) -> TestSelection: ...

    def encode_environment(self, environment: TestEnvironment) -> dict[str, object]: ...

    def decode_environment(self, raw: object) -> TestEnvironment: ...

    def encode_gate_report(self, report: GateReport) -> dict[str, object]: ...

    def decode_gate_report(self, raw: object) -> GateReport: ...
