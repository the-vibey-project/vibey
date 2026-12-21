# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads the project's `isolation` record at `vm` level and builds the launcher.

The record was validated when the file was read (`domain/config.py`); it is checked again here
because the worker reads it back from the database, not from the file.
"""

import shutil
from collections.abc import Callable, Mapping
from typing import Final

from vibey.domain.engine.egress import EgressPolicy, EgressRuleError
from vibey.domain.engine.vm_template import VmTemplateReference
from vibey.infrastructure.engine.container.docker_cli import DockerCli
from vibey.infrastructure.engine.container.egress_gate_lifecycle import DockerRunner
from vibey.infrastructure.engine.container.interfaces.container_interfaces import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.vm.config import VmConfig, VmRuntimeUnavailable
from vibey.infrastructure.engine.vm.engine_launcher import VmEngineLauncher
from vibey.infrastructure.engine.vm.host_egress_gate import HostEgressGate
from vibey.infrastructure.engine.vm.lima_runtime import UNAVAILABLE, LimaRuntime

_SIZES: Final = (("vm_cpus", 2), ("vm_memory_gib", 4), ("vm_disk_gib", 20))


class VmIsolation:
    """Declared by nothing: it is a reader, not a seam."""

    @classmethod
    def launcher_from(
        cls,
        raw: Mapping[str, object],
        *,
        runner: DockerRunner | None = None,
        gate: HostEgressGate | None = None,
        which: Callable[[str], str | None] | None = None,
    ) -> EngineLauncherInterface:
        template = raw.get("vm_template")
        if not isinstance(template, str) or not template.strip():
            raise ValueError("isolation.vm_template is required when isolation.level is vm")
        template = VmTemplateReference.check(template.strip())
        limactl = raw.get("vm_limactl", "limactl")
        if not isinstance(limactl, str) or not limactl.strip() or limactl.startswith("-"):
            raise ValueError("isolation.vm_limactl must be a command name or path")
        sizes = {key: cls._size(raw, key, default) for key, default in _SIZES}
        entries = raw.get("egress", [])
        if not isinstance(entries, list):
            raise ValueError("isolation.egress must be a list")
        try:
            policy = EgressPolicy.parse(entries)
        except EgressRuleError as error:
            raise ValueError(f"isolation.egress: {error}") from error
        config = VmConfig(
            template,
            sizes["vm_cpus"],
            sizes["vm_memory_gib"],
            sizes["vm_disk_gib"],
            limactl.strip(),
        )
        runtime = LimaRuntime(config, runner or DockerCli(), which=which or shutil.which)
        # Refused when the worker starts, not when the first session needs it hours in.
        if not runtime.is_installed():
            raise VmRuntimeUnavailable(UNAVAILABLE.format(binary=config.limactl))
        return VmEngineLauncher(runtime, gate or HostEgressGate(policy))

    @staticmethod
    def _size(raw: Mapping[str, object], key: str, default: int) -> int:
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"isolation.{key} must be a whole number of at least 1")
        return value
