# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.models.postgres_version import PostgresVersion


@dataclass(frozen=True, slots=True)
class PostgresStatus:
    """The locally discoverable PostgreSQL installation state."""

    installed: bool
    running: bool
    supported: bool
    version: PostgresVersion | None
    detail: str

    @property
    def ready(self) -> bool:
        """Whether a supported local server accepts connections."""
        return self.installed and self.supported and self.running
