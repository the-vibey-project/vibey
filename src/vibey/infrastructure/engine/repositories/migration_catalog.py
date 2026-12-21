# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from importlib.resources import files
from pathlib import Path
from typing import ClassVar

from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.models.no_migrations_found import NoMigrationsFound
from vibey.infrastructure.engine.repositories.interfaces.migration_catalog_interface import (
    MigrationCatalogInterface,
)
from vibey.infrastructure.engine.repositories.migrator import Migrator


class MigrationCatalog(MigrationCatalogInterface):
    """The migrations one directory holds, in the order they apply.

    The directory is a constructor argument, not a constant: `packaged()` names the one
    the distribution ships, and anything else -- a test's scratch directory, an adopter's
    own layout -- passes its own.
    """

    PACKAGE: ClassVar[str] = "vibey.infrastructure.engine.db"
    DIRECTORY_NAME: ClassVar[str] = "migrations"

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    @classmethod
    def packaged(cls) -> MigrationCatalog:
        """The migrations this distribution ships, resolved through the import system.

        `importlib.resources` rather than `__file__` arithmetic: it asks the package
        where it was imported from, which is the same answer for an editable checkout,
        the image's venv and a wheel in site-packages.
        """
        return cls(Path(str(files(cls.PACKAGE) / cls.DIRECTORY_NAME)))

    @property
    def directory(self) -> Path:
        return self._directory

    def migrations(self) -> tuple[Migration, ...]:
        """Every migration in the directory, or `NoMigrationsFound` when there are none."""
        found = Migrator.discover_migrations(self._directory)
        if not found:
            raise NoMigrationsFound(self._directory)
        return found
