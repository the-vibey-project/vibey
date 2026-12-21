# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.config_record_interface import (
    ConfigRecordInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.platform_config_interface import (
        PlatformConfigInterface,
    )


@runtime_checkable
class RunnersConfigInterface(ConfigRecordInterface, Protocol):
    """`[runners]`: how the machine serving the sovereign lane is stood up (12.c)."""

    repository: str

    unit_prefix: str

    install_dir: str

    launch_agents_dir: str

    log_dir: str

    gh_config_dir: str

    image: str

    runner_version: str

    container_model_url: str

    egress_gate: bool

    egress_name: str

    egress_network: str

    egress_allow: tuple[str, ...]

    @property
    def model_url_in_container(self) -> str: ...

    require_ac: bool

    throttle_seconds: int

    max_failures: int

    launchd_settle_seconds: int

    path: str

    heartbeat_scheduler: str

    heartbeat_interval_minutes: int

    heartbeat_python: str

    heartbeat_log_dir: str

    heartbeat_clone_dir: str

    systemd_user_dir: str

    def resolved_gh_config_dir(self, home: Path) -> Path:
        """`gh_config_dir` against `home`, with `..` and every symlink resolved."""
        ...

    def shares_operator_gh_dir(self, home: Path, environ: Mapping[str, str]) -> bool:
        """Whether `gh_config_dir` resolves to gh's own default directory."""
        ...

    def registration(self, platform: PlatformConfigInterface) -> tuple[str, str, str]:
        """`(owner/name, registration URL, problem)`; the problem is empty when resolvable."""
        ...
