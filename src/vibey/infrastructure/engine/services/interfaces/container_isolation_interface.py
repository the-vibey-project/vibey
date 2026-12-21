# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ContainerIsolation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
        EngineLauncherInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.subprocess_gate_runner_interface import (
        SubprocessGateRunnerInterface,
    )


@runtime_checkable
class ContainerIsolationInterface(Protocol):
    @property
    def level(self) -> IsolationLevel:
        """What every run of this project is: its launcher's level, or `worktree` with none."""
        ...

    @property
    def launcher(self) -> EngineLauncherInterface | None: ...

    @classmethod
    def from_config(
        cls, config: Mapping[str, object], *, runner: Any | None = ...
    ) -> ContainerIsolationInterface: ...

    def applied_to_gates(
        self, runner: SubprocessGateRunnerInterface
    ) -> SubprocessGateRunnerInterface:
        """`runner` running every gate command in a container, when container isolation is on; otherwise `runner` unchanged."""
        ...

    def applied_to(self, adapter: EngineAdapterInterface) -> EngineAdapterInterface:
        """`adapter` running its sessions in containers, when it spawns loop processes and container isolation is on; any other adapter is returned unchanged."""
        ...
