# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus


@dataclass(frozen=True, slots=True)
class MigrationReport:
    """What `vibey migrate` did, and the guard as the application will see it."""

    applied: tuple[str, ...]
    reconciled_role: str | None
    guard: LedgerGuardStatus | None
