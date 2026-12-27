# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_scope import HubScope


@runtime_checkable
class HubPairingInterface(Protocol):
    """Offers, claims, lists and revokes device pairings for one running hub."""

    def offer(self, scopes: frozenset[HubScope]) -> dict[str, object]:
        """A new 6-digit offer of `scopes`, with its expiry and pairing URI."""
        ...

    async def claim(self, code: str, name: str) -> dict[str, object]:
        """Spends the offer and pairs a device: its id, its key (once) and its scopes."""
        ...

    def devices(self) -> list[dict[str, object]]:
        """Every paired device, without its key."""
        ...

    async def revoke(self, device_id: str) -> bool:
        """Revokes the device at once; False when it was not paired."""
        ...
