# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HostClientSpec` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.client_homes_interface import ClientHomesInterface


@runtime_checkable
class HostClientSpecInterface(Protocol):
    def config_path(
        self,
        *,
        home_dir: str,
        project_dir: str,
        platform: str,
        homes: ClientHomesInterface | None = ...,
    ) -> str:
        """Where the client's config lives. `homes` are where the person moved clients' config: Zed on Linux follows a Flatpak install, else `XDG_CONFIG_HOME` (macOS always reads `~/.config/zed`); Codex follows `CODEX_HOME`."""
        ...

    def presence_path(
        self, *, home_dir: str, platform: str, homes: ClientHomesInterface | None = ...
    ) -> str:
        """The folder whose existence says this client is installed for this user: its config folder for a user-scope client, its own user folder for a project-scope one."""
        ...

    def skills_folder(
        self, *, home_dir: str, homes: ClientHomesInterface | None = ...
    ) -> str | None:
        """The client's user-level skills folder, for those that read one (Claude Code, Codex); None for the others."""
        ...
