# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HostEgressGate` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint


@runtime_checkable
class HostEgressGateInterface(Protocol):
    @staticmethod
    def free_port() -> int: ...

    async def ensure(self) -> GateEndpoint: ...

    async def stop(self) -> None: ...
