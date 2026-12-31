# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.controllers.interfaces.hub_settings_loader_interface import (
    HubSettingsLoaderInterface,
)
from vibey.infrastructure.engine.models.hub_settings import HubSettings


class HubSettingsLoader(HubSettingsLoaderInterface):
    """Reads `[hub]` from a vibey.toml, and only `[hub]`.

    Declared by `interfaces/settings_interface.py::HubSettingsLoaderInterface`."""

    def load(self, path: Path) -> HubSettings:
        return self.from_table(self._table(path))

    def load_trusted(self, user: Path, project: Path) -> HubSettings:
        """`[hub]` as the person grants it, narrowed by a project's (SP-ACP Task 11a).

        Every key comes from `user`, the person's own `vibey.toml` -- the state folder, so the
        agent token and the runtime record, and the ceiling on what an agent may do. The
        `vibey.toml` of the folder a client opened (`project`) may be a cloned repository's, so
        the one key it is heard on is `agent_scopes`, and only to narrow: what is kept is what
        both grant. A project that declares no `agent_scopes` changes nothing; one whose `[hub]`
        cannot be read is refused (`ConfigError`), never ignored."""
        mine = self.load(user)
        if not project.exists() or project.resolve() == user.resolve():
            return mine
        table = self._table(project)
        if "agent_scopes" not in table:
            return mine
        narrowed = self._agent_scopes(table["agent_scopes"])
        return replace(mine, agent_scopes=mine.agent_scopes & narrowed)

    @staticmethod
    def _table(path: Path) -> dict[str, Any]:
        try:
            text = path.read_text()
        except FileNotFoundError:
            return {}
        except (OSError, UnicodeDecodeError) as exc:
            raise ConfigError(str(path), f"cannot be read: {exc}") from exc
        try:
            data = Config.parse_toml_string(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(str(path), f"is not valid TOML: {exc}") from exc
        table = data.get("hub", {})
        if not isinstance(table, dict):
            raise ConfigError("hub", "must be a table")
        return table

    def from_table(self, table: dict[str, Any]) -> HubSettings:
        from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport

        unknown = sorted(set(table) - SettingsSupport.KEYS)
        if unknown:
            raise ConfigError("hub", f"unknown key(s) {', '.join(unknown)}")
        lan = table.get("lan", False)
        if not isinstance(lan, bool):
            raise ConfigError("hub.lan", "must be true or false")
        port = table.get("port", SettingsSupport.DEFAULT_PORT)
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ConfigError("hub.port", "must be a port number from 1 to 65535")
        names = table.get("names", [])
        if not isinstance(names, list) or not all(
            isinstance(name, str) and name.strip() for name in names
        ):
            raise ConfigError("hub.names", "must be a list of host names")
        state_dir = table.get("state_dir", "")
        if not isinstance(state_dir, str):
            raise ConfigError("hub.state_dir", "must be a path")
        lane_roots = table.get("lane_roots", [])
        if not isinstance(lane_roots, list) or not all(
            isinstance(root, str) and root.strip() for root in lane_roots
        ):
            raise ConfigError("hub.lane_roots", "must be a list of directories")
        projects_root = table.get("projects_root", "")
        if not isinstance(projects_root, str):
            raise ConfigError("hub.projects_root", "must be a path")
        if projects_root and not Path(projects_root).expanduser().is_absolute():
            raise ConfigError(
                "hub.projects_root",
                "must be an absolute path (or start with ~): a device must never reach a folder by a relative one",
            )
        device_commands = table.get("device_commands", False)
        if not isinstance(device_commands, bool):
            raise ConfigError("hub.device_commands", "must be true or false")
        agent_scopes = self._agent_scopes(table.get("agent_scopes"))
        defaults = HubSettings()
        return HubSettings(
            lan=lan,
            port=port,
            names=frozenset(name.strip().lower() for name in names),
            state_dir=Path(state_dir).expanduser() if state_dir else defaults.state_dir,
            lane_roots=tuple(Path(root).expanduser() for root in lane_roots),
            projects_root=Path(projects_root).expanduser() if projects_root else None,
            agent_scopes=agent_scopes,
            device_commands=device_commands,
        )

    @staticmethod
    def _agent_scopes(raw: object) -> frozenset[HubScope]:
        """`[hub] agent_scopes`: absent means the default ceiling, an empty list means no
        agent access at all, and a name the hub does not define is refused."""
        if raw is None:
            return HubScopeSupport.AGENT_DEFAULT_SCOPES
        if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
            raise ConfigError("hub.agent_scopes", "must be a list of scope names")
        try:
            return frozenset(HubScope(item.strip().lower()) for item in raw)
        except ValueError as exc:
            known = ", ".join(scope.value for scope in HubScope)
            raise ConfigError("hub.agent_scopes", f"{exc}; the scopes are {known}") from exc
