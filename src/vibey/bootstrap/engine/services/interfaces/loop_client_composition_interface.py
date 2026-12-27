# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composition of one process's loop client. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
        LoopClientInterface,
    )


@runtime_checkable
class LoopClientCompositionInterface(Protocol):
    """Opens a started loop client over its own broker connection, and closes both."""

    async def open(self) -> LoopClientInterface:
        """A started client; a second call returns the same one."""
        ...

    async def aclose(self) -> None:
        """Stop the client and close its connection; safe when `open` never succeeded."""
        ...
