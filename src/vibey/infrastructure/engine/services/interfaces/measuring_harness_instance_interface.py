# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasuringHarnessInstance` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.test_run_request import TestRunRequest
    from vibey.domain.engine.models.test_run_result import TestRunResult


@runtime_checkable
class MeasuringHarnessInstanceInterface(Protocol):
    async def handle(
        self, request: TestRunRequest, *, delivery_count: int = 0
    ) -> TestRunResult: ...

    async def abandon_current(self) -> None: ...
