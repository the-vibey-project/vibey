# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a `vm` job needs, read once from the project's `isolation` record."""

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.engine.container.egress_gate_lifecycle import DockerRunner

INSTANCE_PREFIX = "vibey-vm-"
"""Every instance this package creates starts with this: the only label Lima gives an instance
that outlives the process, so it is how `limactl list` finds what a killed worker left."""


class VmRuntimeError(RuntimeError):
    """The VM or the isolation around it could not be brought up correctly."""


class VmRuntimeUnavailable(VmRuntimeError, ValueError):
    """`isolation.level = "vm"` was asked for and the hypervisor tooling is not installed.

    A `ValueError` too: at worker start it is a project record the worker cannot honour, and is
    refused the way every other such record is (`ContainerIsolation.from_config`).
    """


@dataclass(slots=True, frozen=True)
class VmConfig:
    template: str
    cpus: int = 2
    memory_gib: int = 4
    disk_gib: int = 20
    limactl: str = "limactl"


@dataclass(slots=True, frozen=True)
class VmSpec:
    """One instance to create: its name, the single directory it may write, and its label."""

    name: str
    run_id: str
    worktree: Path
    proxy_host: str
    proxy_port: int


__all__ = [
    "INSTANCE_PREFIX",
    "DockerRunner",
    "VmConfig",
    "VmRuntimeError",
    "VmRuntimeUnavailable",
    "VmSpec",
]
