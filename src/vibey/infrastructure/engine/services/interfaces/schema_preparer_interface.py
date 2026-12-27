# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for bringing a database to the migrated, guarded state.

Mirrors `vibey/infrastructure/db/database_setup.py` (ADR-0016, ADR-0055). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
    from vibey.infrastructure.engine.models.migration import Migration


@runtime_checkable
class SchemaPreparerInterface(Protocol):
    """What `build_app()` runs on every start."""

    async def prepare(
        self, app: Any, endpoints: DatabaseEndpoints, migrations: tuple[Migration, ...]
    ) -> Any:
        """Migrate with the role allowed to, or verify nothing is pending; return the
        guard as the application's connection sees it."""
        ...
