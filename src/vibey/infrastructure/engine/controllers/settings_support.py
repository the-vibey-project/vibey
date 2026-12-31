# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.controllers.interfaces.settings_support_interface import (
    SettingsSupportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.controllers.hub_settings_loader import HubSettingsLoader


class SettingsSupport(SettingsSupportInterface):
    """`[hub]` in vibey.toml: whether the hub may leave the loopback interface, and how.

    Every key is optional and the defaults are the closed ones (ADR-0067, 12.c):

    ```toml
    [hub]
    lan = false           # true declares that the hub may listen on a LAN address
    port = 8765           # the port `vibey serve` listens on
    names = []            # extra Host names a request may use, e.g. "studio.local"
    state_dir = ""        # where the hub keeps its token and runtime file; "" = the default
    lane_roots = []       # where to look for lanes; [] = the directory `vibey serve` runs in
    projects_root = ""    # where a paired device may start projects (a folder per project); "" = nowhere
    agent_scopes = ["view", "answer", "run", "acp_sessions"]   # what a host LLM (MCP) or editor (ACP) may do; [] = nothing
    ```

    A missing file or table declares nothing, so the hub stays on loopback. A table that is
    there and malformed raises `ConfigError`: a declaration that cannot be read is not the
    same fact as no declaration (10.f), and an unknown key is refused rather than ignored, so
    a misspelt `lan` never silently means "not declared".
    """

    DEFAULT_PORT: Final = 8765

    """The port `vibey serve` listens on when `[hub] port` is not set."""

    KEYS: Final = frozenset(
        {
            "lan",
            "port",
            "names",
            "state_dir",
            "lane_roots",
            "projects_root",
            "agent_scopes",
            "device_commands",
        }
    )

    """Every key `[hub]` may carry."""

    @classmethod
    @functools.cache
    def hub_settings(cls) -> HubSettingsLoader:
        from vibey.infrastructure.engine.controllers.hub_settings_loader import HubSettingsLoader

        return HubSettingsLoader()

    """The loader `vibey serve` and `vibey doctor` read `[hub]` through."""
