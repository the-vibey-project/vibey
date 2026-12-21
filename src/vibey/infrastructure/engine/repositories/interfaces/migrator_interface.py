# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Migrator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.migration import Migration


@runtime_checkable
class MigratorInterface(Protocol):
    @staticmethod
    def discover_migrations(directory: Path) -> tuple[Migration, ...]: ...

    @staticmethod
    async def apply_migrations(
        conn: Any, migrations: tuple[Migration, ...], *, check_only: bool = ...
    ) -> tuple[str, ...]:
        """`PostgresMigrator().apply` with the default wait."""
        ...
