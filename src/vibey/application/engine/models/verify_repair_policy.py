# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import timedelta

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)


@dataclass(frozen=True, slots=True)
class VerifyRepairPolicy:
    """What turns a deterministic gate failure into a repair loop instead
    of a burned escalation ladder. Caught live: build.verify retries
    re-ran the same failing command with nothing in between able to
    change the code, so seven attempts burned to a terminal failure in
    minutes while the fix needed one engine session on the item branch."""

    ledger_reader: LedgerReaderInterface
    clock: ClockInterface
    max_rounds: int = 3
    backoff: timedelta = timedelta(minutes=10)
    gates: HumanGateRepositoryInterface | None = None
    """When present, an answered exhausted-gate for this job can raise
    the round bound (see granted_max_rounds)."""
