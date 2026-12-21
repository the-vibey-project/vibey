# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads the project's `isolation` record and, at `container` level, builds the launcher.

Read off the stored config record the way `engine_environment` is: unset or `worktree` means no
launcher and the engines run on the host as they always have. `vm` is built by
`vm/isolation.py` (Lima, one VM per session) and refused here, with the doctor-style message, when
its hypervisor tooling is absent rather than quietly run unisolated.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.domain.engine.services.image_reference import ImageReference
from vibey.infrastructure.engine.models.docker_cli import DockerCli
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.engine_container_launcher import EngineContainerLauncher
from vibey.infrastructure.engine.services.interfaces.container_isolation_interface import (
    ContainerIsolationInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.oci_container_executor import OciContainerExecutor
from vibey.infrastructure.engine.services.vm_isolation import VmIsolation

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner


class ContainerIsolation(ContainerIsolationInterface):
    """Declared by nothing: it is a reader, not a seam."""

    def __init__(self, launcher: EngineLauncherInterface | None) -> None:
        self._launcher = launcher

    @property
    def level(self) -> IsolationLevel:
        """What every run of this project is: its launcher's level, or `worktree` with none."""
        return IsolationLevel.WORKTREE if self._launcher is None else self._launcher.level

    @property
    def launcher(self) -> EngineLauncherInterface | None:
        return self._launcher

    @classmethod
    def from_config(
        cls, config: Mapping[str, object], *, runner: EgressGateLifecycle.DockerRunner | None = None
    ) -> "ContainerIsolation":
        raw = config.get("isolation")
        if raw is None:
            return cls(None)
        if not isinstance(raw, Mapping):
            raise ValueError("isolation project config must be an object")
        level = raw.get("level", "worktree")
        if level == "worktree":
            return cls(None)
        if level == "vm":
            return cls(VmIsolation.launcher_from(raw, runner=runner))
        if level != "container":
            raise ValueError(
                f"isolation.level {level!r} has no runtime: use worktree, container or vm"
            )
        image, gate_image = cls._named(raw, "image"), cls._named(raw, "gate_image")
        entries = raw.get("egress", [])
        if not isinstance(entries, list):
            raise ValueError("isolation.egress must be a list")
        try:
            policy = EgressPolicy.parse(entries)
        except EgressRuleError as error:
            raise ValueError(f"isolation.egress: {error}") from error
        docker = runner or DockerCli()
        runtime = OciContainerExecutor.detect_runtime()
        gate = EgressGateLifecycle(policy, image=gate_image, runner=docker, runtime=runtime)
        return cls(EngineContainerLauncher(gate, image=image, runner=docker, runtime=runtime))

    @staticmethod
    def _named(raw: Mapping[str, object], key: str) -> str:
        value = raw.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"isolation.{key} is required when isolation.level is container")
        return ImageReference.check(value.strip())

    def applied_to_gates(self, runner: "SubprocessGateRunner") -> "SubprocessGateRunner":
        """`runner` running every gate command in a container, when container isolation is
        on; otherwise `runner` unchanged."""
        return runner if self._launcher is None else runner.with_launcher(self._launcher)

    def applied_to(self, adapter: EngineAdapterInterface) -> EngineAdapterInterface:
        """`adapter` running its sessions in containers, when it spawns loop processes and
        container isolation is on; any other adapter is returned unchanged."""
        # Imported here: the adapter module imports the container package's interfaces.
        from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter

        if self._launcher is not None and isinstance(adapter, LoopProcessAdapter):
            return replace(adapter, launcher=self._launcher)
        return adapter
