# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads the project's `isolation` record at `vm` level and builds the launcher.

The record was validated when the file was read (`domain/config.py`); it is checked again here
because the worker reads it back from the database, not from the file.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping
from typing import Final

from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.domain.engine.services.vm_template_reference import VmTemplateReference
from vibey.infrastructure.engine.models.docker_cli import DockerCli
from vibey.infrastructure.engine.models.vm_config import VmConfig
from vibey.infrastructure.engine.models.vm_runtime_unavailable import VmRuntimeUnavailable
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.host_egress_gate import HostEgressGate
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.vm_isolation_interface import (
    VmIsolationInterface,
)
from vibey.infrastructure.engine.services.lima_runtime import LimaRuntime
from vibey.infrastructure.engine.services.vm_engine_launcher import VmEngineLauncher


class VmIsolation(VmIsolationInterface):
    """Declared by nothing: it is a reader, not a seam."""

    _SIZES: Final = (("vm_cpus", 2), ("vm_memory_gib", 4), ("vm_disk_gib", 20))

    @classmethod
    def launcher_from(
        cls,
        raw: Mapping[str, object],
        *,
        runner: EgressGateLifecycle.DockerRunner | None = None,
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
        sizes = {key: cls._size(raw, key, default) for key, default in VmIsolation._SIZES}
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
            raise VmRuntimeUnavailable(LimaRuntime.UNAVAILABLE.format(binary=config.limactl))
        return VmEngineLauncher(runtime, gate or HostEgressGate(policy))

    @staticmethod
    def _size(raw: Mapping[str, object], key: str, default: int) -> int:
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"isolation.{key} must be a whole number of at least 1")
        return value
