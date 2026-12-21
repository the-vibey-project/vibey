# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.infrastructure.engine.repositories.interfaces.app_role_grants_interface import (
    AppRoleGrantsInterface,
)


@dataclass(frozen=True, slots=True)
class AppRoleGrants(AppRoleGrantsInterface):
    """The privileges the application role holds: nothing else, on nothing else.

    Declared once, here, and derived from the application's own queries
    (`infrastructure/db/*_repository.py`, `cli/main.py`, `cluster_preflight.py`).
    A table missing from `tables` is one the application never touches; a privilege
    missing from a table's tuple is one no query of its needs. A new query that needs
    more fails its tests with `permission denied` -- the suite runs as this role --
    and the fix is a line here, in review, never a broader grant.
    """

    tables: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    sequences: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    functions: tuple[str, ...] = ()

    def ledger_privileges(self) -> tuple[str, ...]:
        from vibey.infrastructure.engine.repositories.ledger_guard import LedgerGuard

        return self.tables.get(LedgerGuard.LEDGER_TABLE, ())
