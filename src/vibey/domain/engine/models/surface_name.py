# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class SurfaceName(StrEnum):
    """A sovereign surface that has a lane."""

    TRACKER = "tracker"
    DOCS = "docs"
    SECRETS = "secrets"
    FILES = "files"
    EMAIL = "email"
    SMS = "sms"
    MESSAGING = "messaging"
    CONFIGURATION = "configuration"
    CACHE = "cache"
    BLOB = "blob"
    SIEM = "siem"

    @property
    def config_table(self) -> str:
        """The `vibey.toml` table that configures this surface."""
        return "config_store" if self is SurfaceName.CONFIGURATION else self.value
