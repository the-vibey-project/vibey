# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What was read out of one project's ledger archive (vibey#114)."""

from dataclasses import dataclass

from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface


@dataclass(frozen=True, slots=True)
class LedgerArchiveContents:
    """The segments from seq 1 as far as the entries run, and what was wrong with the
    objects themselves. The segments are not verified: that is the hash walk's work."""

    segments: tuple[LedgerSegmentInterface, ...]
    findings: tuple[SegmentWalkFinding, ...] = ()

    @property
    def last_seq(self) -> int:
        return self.segments[-1].last_seq if self.segments else 0
