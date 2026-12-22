# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
        CloudClientPortInterface,
    )


@runtime_checkable
class CloudClientSelectorInterface(Protocol):
    """Picks the cloud CLI adapter for a declared `[deploy].target`."""

    def targets(self) -> tuple[str, ...]:
        """The targets that have an adapter."""
        ...

    def login_hint(self, target: str) -> str:
        """What the operator has to set up before `target`'s CLI can be used."""
        ...

    async def select(self, target: str) -> CloudClientPortInterface | None:
        """The target's adapter, or None when its CLI is missing or not logged in."""
        ...
