# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.services.interfaces.host_client_spec_interface import (
    HostClientSpecInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.client_homes import ClientHomes
    from vibey.domain.engine.services.host_clients import HostClients


@dataclass(frozen=True, slots=True)
class HostClientSpec(HostClientSpecInterface):
    client_id: str
    label: str
    scope: HostClients.ConfigScope
    format: HostClients.ConfigFormat
    root_key: str
    include_stdio_type: bool
    description: str
    protocol: HostClients.ClientProtocol = "mcp"
    """What the entry launches: `vibey mcp` (an MCP server) or `vibey acp` (an ACP agent)."""
    entry_type: str | None = None
    """When set, the entry's `type` and an empty `env` (Zed's custom agent servers)."""

    def config_path(
        self,
        *,
        home_dir: str,
        project_dir: str,
        platform: str,
        homes: ClientHomes | None = None,
    ) -> str:
        """Where the client's config lives. `homes` are where the person moved clients' config:
        Zed on Linux follows a Flatpak install, else `XDG_CONFIG_HOME` (macOS always reads
        `~/.config/zed`); Codex follows `CODEX_HOME`."""
        from vibey.domain.engine.services.host_clients import HostClients

        if homes is None:
            homes = HostClients.no_homes()
        home = home_dir.rstrip("/")
        proj = project_dir.rstrip("/")
        if self.client_id == "zed":
            if platform != "darwin" and homes.zed_flatpak:
                return f"{home}/.var/app/{HostClients.ZED_FLATPAK_ID}/config/zed/settings.json"
            xdg = homes.xdg_config_home or ""
            if platform != "darwin" and xdg.startswith("/"):
                return f"{xdg.rstrip('/')}/zed/settings.json"
            return f"{home}/.config/zed/settings.json"
        if self.client_id == "claude_code":
            return f"{proj}/.mcp.json"
        if self.client_id == "claude_desktop":
            if platform == "darwin":
                return f"{home}/Library/Application Support/Claude/claude_desktop_config.json"
            return f"{home}/.config/Claude/claude_desktop_config.json"
        if self.client_id == "codex":
            return f"{homes.codex(home)}/config.toml"
        if self.client_id == "cursor":
            return f"{home}/.cursor/mcp.json"
        if self.client_id == "vscode":
            return f"{proj}/.vscode/mcp.json"
        # gemini_cli
        return f"{home}/.gemini/settings.json"

    def presence_path(
        self, *, home_dir: str, platform: str, homes: ClientHomes | None = None
    ) -> str:
        """The folder whose existence says this client is installed for this user: its
        config folder for a user-scope client, its own user folder for a project-scope one."""
        from vibey.domain.engine.services.host_clients import HostClients

        if homes is None:
            homes = HostClients.no_homes()
        home = home_dir.rstrip("/")
        if self.client_id == "claude_code":
            return homes.claude(home)
        if self.client_id == "vscode":
            if platform == "darwin":
                return f"{home}/Library/Application Support/Code"
            return f"{home}/.config/Code"
        config = self.config_path(home_dir=home, project_dir="", platform=platform, homes=homes)
        return config.rsplit("/", 1)[0]

    def skills_folder(self, *, home_dir: str, homes: ClientHomes | None = None) -> str | None:
        """The client's user-level skills folder, for those that read one (Claude Code, Codex);
        None for the others."""
        from vibey.domain.engine.services.host_clients import HostClients

        if homes is None:
            homes = HostClients.no_homes()
        if self.client_id == "claude_code":
            return f"{homes.claude(home_dir)}/skills"
        if self.client_id == "codex":
            return f"{homes.codex(home_dir)}/skills"
        return None
