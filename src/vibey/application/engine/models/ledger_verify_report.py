# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The result of `vibey ledger verify` (vibey#114)."""

from dataclasses import dataclass

from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding


@dataclass(frozen=True, slots=True)
class LedgerVerifyReport:
    deep: bool
    segments: int
    latest_seq: int
    database_findings: tuple[SegmentWalkFinding, ...]
    # None: no blob surface is configured, so the archive was not checked.
    archived_through: int | None
    archive_findings: tuple[SegmentWalkFinding, ...]

    @property
    def ok(self) -> bool:
        return not self.database_findings and not self.archive_findings
