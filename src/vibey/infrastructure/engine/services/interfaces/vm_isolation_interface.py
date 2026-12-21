# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VmIsolation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
        EngineLauncherInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.host_egress_gate_interface import (
        HostEgressGateInterface,
    )


@runtime_checkable
class VmIsolationInterface(Protocol):
    @classmethod
    def launcher_from(
        cls,
        raw: Mapping[str, object],
        *,
        runner: Any | None = ...,
        gate: HostEgressGateInterface | None = ...,
        which: Callable[[str], str | None] | None = ...,
    ) -> EngineLauncherInterface: ...
