# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MigrationCatalog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.migration import Migration


@runtime_checkable
class MigrationCatalogInterface(Protocol):
    @classmethod
    def packaged(cls) -> MigrationCatalogInterface:
        """The migrations this distribution ships, resolved through the import system."""
        ...

    @property
    def directory(self) -> Path: ...

    def migrations(self) -> tuple[Migration, ...]:
        """Every migration in the directory, or `NoMigrationsFound` when there are none."""
        ...
