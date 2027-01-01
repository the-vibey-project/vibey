# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Installed distributions, stated rather than discovered (#801)."""

from collections.abc import Mapping
from pathlib import Path


class ScriptedDistributions:
    """Implements `InstalledDistributionsInterface`: `{name: version}`; anything else is not
    installed, and nothing is installed from source or owns a file."""

    def __init__(self, versions: Mapping[str, str] | None = None) -> None:
        self.versions = dict(versions or {})

    def version(self, distribution: str) -> str | None:
        return self.versions.get(distribution)

    def build_identity(self, distribution: str) -> str | None:
        return None

    def installed_from_source(self, distribution: str) -> bool:
        return False

    def installs(self, distribution: str, path: Path) -> bool:
        return False
