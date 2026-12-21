# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.repositories.interfaces.ledger_guard_status_interface import (
    LedgerGuardStatusInterface,
)


@dataclass(frozen=True, slots=True)
class LedgerGuardStatus(LedgerGuardStatusInterface):
    """Whether the application's connection can rewrite the ledger, and why."""

    role: str
    problems: tuple[str, ...] = ()

    @property
    def in_force(self) -> bool:
        return not self.problems

    def describe(self) -> str:
        if self.in_force:
            return f"in force: {self.role} can read and append to the ledger and nothing more"
        return f"NOT in force for {self.role}: " + "; ".join(self.problems)
