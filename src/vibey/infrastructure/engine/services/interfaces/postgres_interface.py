# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Postgres` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion


@runtime_checkable
class PostgresInterface(Protocol):
    @staticmethod
    def parse_postgres_version(text: str) -> PostgresVersion | None:
        """Parse ``psql``/``pg_config`` output without depending on its suffix."""
        ...

    @staticmethod
    def parse_postgres_server_version(value: str | int) -> PostgresVersion | None:
        """Parse PostgreSQL's numeric ``server_version_num`` setting."""
        ...
