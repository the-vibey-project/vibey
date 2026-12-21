# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalDatabaseSetup` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.local_database_report import LocalDatabaseReport
    from vibey.infrastructure.engine.services.interfaces.owner_migration_interface import (
        OwnerMigrationInterface,
    )


@runtime_checkable
class LocalDatabaseSetupInterface(Protocol):
    @staticmethod
    def new_password() -> str: ...

    @staticmethod
    def owner_migration(passfile: Path, environ: Mapping[str, str]) -> OwnerMigrationInterface:
        """`vibey migrate`'s runner, connecting with `passfile`'s passwords."""
        ...

    def apply(self) -> LocalDatabaseReport: ...
