# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubPairing` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_scope import HubScope


@runtime_checkable
class HubPairingInterface(Protocol):
    def offer(self, scopes: frozenset[HubScope]) -> dict[str, object]:
        """A new offer of `scopes`: its code, when it expires, and the pairing URI."""
        ...

    async def claim(self, code: str, name: str) -> dict[str, object]:
        """Spends the offer `code` names and pairs a device called `name`: its id, its key (shown this once) and its scopes. A wrong, spent or expired code is refused."""
        ...

    def devices(self) -> list[dict[str, object]]:
        """Every paired device, without its key."""
        ...

    async def revoke(self, device_id: str) -> bool:
        """Revokes the device: refused from its next request. False when it was not paired."""
        ...
