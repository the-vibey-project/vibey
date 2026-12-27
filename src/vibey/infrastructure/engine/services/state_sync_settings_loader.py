# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from pathlib import Path
from typing import Final

from vibey.domain.engine.services.conflict_rules import ConflictRules
from vibey.infrastructure.engine.models.state_sync_settings import StateSyncSettings
from vibey.infrastructure.engine.services.interfaces.state_sync_settings_loader_interface import (
    StateSyncSettingsLoaderInterface,
)


class StateSyncSettingsLoader(StateSyncSettingsLoaderInterface):
    """Reads `VIBEY_STATE_*`. Declared by
    `interfaces/settings_interface.py::StateSyncSettingsLoaderInterface`."""

    PREFIX: Final[str] = "VIBEY_STATE_"

    def load(self, environ: Mapping[str, str]) -> StateSyncSettings:
        defaults = StateSyncSettings()

        def text(name: str, default: str) -> str:
            return environ.get(self.PREFIX + name, "").strip() or default

        attempts_text = text("ATTEMPTS", str(defaults.attempts))
        try:
            attempts = int(attempts_text)
        except ValueError:
            raise ValueError(f"{self.PREFIX}ATTEMPTS must be a whole number") from None
        if attempts < 1:
            raise ValueError(f"{self.PREFIX}ATTEMPTS must be at least 1")
        branch = text("BRANCH", defaults.branch)
        if branch.startswith("-") or ".." in branch or " " in branch:
            raise ValueError(f"{self.PREFIX}BRANCH is not a branch name: {branch!r}")
        config_home = environ.get("XDG_CONFIG_HOME", "").strip() or str(
            Path(environ.get("HOME", "~")).expanduser() / ".config"
        )
        return StateSyncSettings(
            repository=text("REPOSITORY", defaults.repository),
            branch=branch,
            path=text("PATH", defaults.path),
            pg_url=text("PG_URL", environ.get("VIBEY_PG_URL", "").strip()),
            key=text("KEY", ""),
            key_file=text("KEY_FILE", str(Path(config_home) / "vibey" / "state.key")),
            tables=ConflictRules().apply(text("CONFLICTS", "")),
            attempts=attempts,
        )
