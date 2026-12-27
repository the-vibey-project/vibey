# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, order=True)
class PostgresVersion:
    """A PostgreSQL server version reduced to the fields relevant to support."""

    major: int
    minor: int = 0

    @property
    def supported(self) -> bool:
        """Whether this major is at or above vibey's compatibility floor."""
        from vibey.infrastructure.engine.services.postgres import Postgres

        return self.major >= Postgres.POSTGRES_MIN_MAJOR

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}"
