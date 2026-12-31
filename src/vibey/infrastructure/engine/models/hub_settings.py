# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field
from pathlib import Path

from platformdirs import user_state_dir

from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport


@dataclass(frozen=True, slots=True)
class HubSettings:
    """`[hub]`, read and checked."""

    lan: bool = False
    port: int = SettingsSupport.DEFAULT_PORT
    names: frozenset[str] = field(default_factory=frozenset)
    state_dir: Path = field(default_factory=lambda: Path(user_state_dir("vibey")) / "hub")
    lane_roots: tuple[Path, ...] = ()
    projects_root: Path | None = None
    device_commands: bool = False
    agent_scopes: frozenset[HubScope] = HubScopeSupport.AGENT_DEFAULT_SCOPES
