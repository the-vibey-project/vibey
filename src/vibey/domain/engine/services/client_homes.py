# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.client_homes_interface import ClientHomesInterface


@dataclass(frozen=True, slots=True)
class ClientHomes(ClientHomesInterface):
    """Where clients keep their config when the person moved it: `XDG_CONFIG_HOME` (Zed on
    Linux), `CODEX_HOME` (Codex), `CLAUDE_CONFIG_DIR` (Claude Code), each honoured only when
    absolute, and whether Zed is the Flatpak one. A value type; `from_environ` reads it."""

    xdg_config_home: str | None = None
    codex_home: str | None = None
    claude_config_dir: str | None = None
    zed_flatpak: bool = False
    """Zed runs from Flatpak (Linux): its app folder is there and no native Zed config is."""

    @classmethod
    def from_environ(
        cls,
        environ: Mapping[str, str],
        *,
        home_dir: str,
        platform: str,
        is_dir: Callable[[str], bool],
    ) -> ClientHomes:
        """The homes `environ` names (absolute ones only, trailing slashes dropped). `is_dir`
        is the caller's look at the file system, asked only on Linux for Zed's two folders."""

        from vibey.domain.engine.services.host_clients import HostClients

        def absolute(name: str) -> str | None:
            value = environ.get(name, "").rstrip("/")
            return value if value.startswith("/") else None

        homes = cls(
            xdg_config_home=absolute("XDG_CONFIG_HOME"),
            codex_home=absolute("CODEX_HOME"),
            claude_config_dir=absolute("CLAUDE_CONFIG_DIR"),
        )
        if platform == "darwin":
            return homes
        home = home_dir.rstrip("/")
        native = f"{homes.xdg_config_home or f'{home}/.config'}/zed"
        flatpak = is_dir(f"{home}/.var/app/{HostClients.ZED_FLATPAK_ID}") and not is_dir(native)
        return cls(homes.xdg_config_home, homes.codex_home, homes.claude_config_dir, flatpak)

    def codex(self, home_dir: str) -> str:
        """Codex's own folder: `CODEX_HOME`, else `~/.codex`."""
        return self.codex_home or f"{home_dir.rstrip('/')}/.codex"

    def claude(self, home_dir: str) -> str:
        """Claude Code's own folder: `CLAUDE_CONFIG_DIR`, else `~/.claude`."""
        return self.claude_config_dir or f"{home_dir.rstrip('/')}/.claude"
