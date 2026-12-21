# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


@dataclass(frozen=True, slots=True)
class PostgresInstallResult:
    """The result of an explicit local PostgreSQL installation attempt."""

    ok: bool
    changed: bool
    detail: str
    status: PostgresStatus
    commands: tuple[tuple[str, ...], ...] = ()
