# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubPair` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.hub_pair_command_interface import (
        HubPairCommandInterface,
    )


@runtime_checkable
class HubPairInterface(Protocol):
    @staticmethod
    def own_config() -> Path:
        """The person's own `vibey.toml`, in their configuration folder."""
        ...

    @classmethod
    def hub_pair(cls) -> HubPairCommandInterface: ...

    @staticmethod
    def pair(scope: list[str], host: str | None = ...) -> None:
        """Show a QR code and a 6-digit code a device claims within two minutes."""
        ...

    @staticmethod
    def devices(host: str | None = ...) -> None:
        """List the paired devices."""
        ...

    @staticmethod
    def revoke(device_id: str, host: str | None = ...) -> None:
        """Revoke a device: refused from its next request."""
        ...
