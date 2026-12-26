# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the harness instance. Interfaces declare; they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HarnessInstanceInterface(Protocol):
    async def handle(self, request: Any, *, delivery_count: int = 0) -> Any:
        """The `TestRunResult` that answers a `TestRunRequest`."""
        ...

    async def abandon_current(self) -> None:
        """Stop the run in flight; its answer is not stored."""
        ...
