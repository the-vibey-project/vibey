# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint


@runtime_checkable
class EgressGateLifecycleInterface(Protocol):
    async def ensure(self) -> GateEndpoint:
        """Bring the gate up on a verified `--internal` network, or raise. Safe to repeat."""
        ...

    async def stop(self) -> None:
        """Remove the gate container, then the network it made."""
        ...
