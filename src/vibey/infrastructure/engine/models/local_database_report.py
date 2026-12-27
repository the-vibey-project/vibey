# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.domain.engine.services.local_database_names import LocalDatabaseNames
from vibey.infrastructure.engine.models.migration_report import MigrationReport


@dataclass(frozen=True, slots=True)
class LocalDatabaseReport:
    """What `vibey install --database` did. Carries no password."""

    names: LocalDatabaseNames
    created_roles: tuple[str, ...]
    database_created: bool
    password_file: Path
    migration: MigrationReport
