# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the harness service. Interfaces declare; they never consume."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class TestHarnessServiceInterface(Protocol):
    async def start(self) -> None:
        """Declare the topology, consume the machine's queue and start reconciling."""
        ...

    async def reconcile(self) -> int:
        """Record every dead message as a dead letter; return how many were handled."""
        ...

    async def stop(self, *, grace_seconds: float) -> None:
        """Stop consuming; abandon the run in flight when it outlives the grace."""
        ...
