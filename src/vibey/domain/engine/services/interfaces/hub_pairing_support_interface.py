# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubPairingSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.hub_pairing_policy_interface import (
        HubPairingPolicyInterface,
    )


@runtime_checkable
class HubPairingSupportInterface(Protocol):
    @classmethod
    def hub_pairing(cls) -> HubPairingPolicyInterface: ...
