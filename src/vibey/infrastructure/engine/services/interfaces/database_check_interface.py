# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DatabaseCheck` offers: the signature of its one public method; interfaces declare."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
    from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
        DatabaseSecurityChecksInterface,
    )


@runtime_checkable
class DatabaseCheckInterface(Protocol):
    async def run(
        self,
        dsn: str,
        migrations_dir: Path | None,
        *,
        security: DatabaseSecurityChecksInterface | None = None,
    ) -> tuple[ClusterCheck, ...]:
        """The `database` verdict, then `migrations` when a directory is given, then what
        `security` finds. A database that cannot be read gets the `database` verdict alone."""
        ...
