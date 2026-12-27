# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class RemoteCommandServiceInterface(Protocol):
    """Sends a vibey command to the workflows, and says what it came to. Stateless: a run is
    found again by its request id alone, so any process, or a hub after a restart, can ask."""

    async def start(self, argv: Sequence[str], *, request_id: str | None = ...) -> Any:
        """Dispatch `argv`; the command, with the request id its run will carry. The caller
        may name the id (the hub mints one bound to its starter); otherwise a fresh one is
        made. Either way it is held to `RemoteCommand.REQUEST_ID`."""
        ...

    async def poll(self, request_id: str) -> Any:
        """Where the command with this request id is now."""
        ...

    async def run(self, argv: Sequence[str]) -> Any:
        """Dispatch `argv` and wait for it; a status that is not finished when the wait ran
        out says so in its `detail`."""
        ...
