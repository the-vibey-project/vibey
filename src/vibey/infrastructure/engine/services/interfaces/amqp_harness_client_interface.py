# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `AmqpHarnessClient` adds to the requester port. Interfaces declare; they never
consume."""

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.harness_client_interface import (
    HarnessClientInterface,
)


@runtime_checkable
class AmqpHarnessClientInterface(HarnessClientInterface, Protocol):
    """The requester port over the machine's queue."""

    async def unavailable_reason(self) -> str | None:
        """Why no service would take the run now, or `None` when one consumes the queue."""
        ...

    async def close(self) -> None:
        """Stop consuming the reply queue."""
        ...
