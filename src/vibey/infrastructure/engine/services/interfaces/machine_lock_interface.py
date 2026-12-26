# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the machine's test lock. Interfaces declare; they never consume."""

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MachineLockInterface(Protocol):
    """One lock per machine, held by every process of the run that took it."""

    async def acquire(self, *, timeout_seconds: float, holder: Mapping[str, object]) -> Any:
        """A `MachineLockHoldInterface`, or None when the lock stayed taken past the timeout."""
        ...

    def holder(self) -> dict[str, object] | None:
        """Who holds it, with their liveness, or None when nobody is readably named."""
        ...
