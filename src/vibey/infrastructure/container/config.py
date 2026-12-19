# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Configuration options and data structures for hardened container isolation (Milestone 9)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True, frozen=True)
class ContainerConfig:
    image: str
    worktree_path: Path
    container_worktree_path: str = "/workspace"
    memory_limit: str = "4g"
    cpu_limit: str = "2.0"
    network_mode: str = "none"
    egress_proxy: str | None = None
    """`host:port` of the runner's egress gate (`EgressGateLifecycle`). With it, `network_mode`
    names the network whose only route out is that proxy (an `--internal` network); without
    it, `network_mode` must be `none`."""
    read_only_root: bool = True
    drop_capabilities: Sequence[str] = field(default_factory=lambda: ("ALL",))
    tmpfs_mounts: Sequence[str] = field(
        default_factory=lambda: ("/tmp:rw,noexec,nosuid,size=512m",)  # nosec B108
    )

    security_options: Sequence[str] = field(default_factory=lambda: ("no-new-privileges:true",))
    env_vars: Mapping[str, str] = field(default_factory=dict)
    read_only_paths: Sequence[str] = ()
    """Paths under the worktree mounted read-only over it, so the container cannot rewrite them.
    Relative to the worktree; one that does not exist is skipped."""
    secret_env: Sequence[str] = ()
    """Variable names passed as `-e NAME`: the container runtime reads the value from its own
    environment, so a credential never appears in the `docker run` argument list (visible to
    every local user in `ps`). `env_vars` is for values that are not secret."""


class ContainerNetworkError(ValueError):
    """A network setting that would give a container egress no allow-list governs."""


@dataclass(slots=True, frozen=True)
class ContainerResult:
    exit_code: int
    stdout: str
    stderr: str
