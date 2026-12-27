# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one `vibey ledger archive` did (vibey#114)."""

from dataclasses import dataclass

from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding


@dataclass(frozen=True, slots=True)
class LedgerArchiveReport:
    """`archived_through` and `findings` come from reading the archive back, or, when the
    database's own segments failed their walk, from that walk, with nothing written."""

    segments: int
    written: int
    archived_through: int
    findings: tuple[SegmentWalkFinding, ...]

    @property
    def ok(self) -> bool:
        return not self.findings
