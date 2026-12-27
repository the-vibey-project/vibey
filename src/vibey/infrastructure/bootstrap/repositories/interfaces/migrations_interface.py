# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Migrations` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class MigrationsInterface(Protocol):
    @staticmethod
    def upgrade_to_head(*, alembic_ini: str | Path = ...) -> None: ...

    @staticmethod
    def current(*, alembic_ini: str | Path = ...) -> str | None: ...

    @staticmethod
    def stamp(revision: str, *, alembic_ini: str | Path = ...) -> None: ...

    @staticmethod
    def write_env_py(target_dir: str | Path) -> Path:
        """Write the bundled env.py template to *target_dir*."""
        ...
