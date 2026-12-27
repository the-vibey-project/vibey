# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A ledger rebuilt from its archive (vibey#114)."""

from dataclasses import dataclass

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding


@dataclass(frozen=True, slots=True)
class LedgerRestoreResult:
    """`events` is empty whenever `findings` is not: a damaged archive restores nothing."""

    events: tuple[LedgerEvent, ...]
    findings: tuple[SegmentWalkFinding, ...]

    @property
    def ok(self) -> bool:
        return bool(self.events) and not self.findings
