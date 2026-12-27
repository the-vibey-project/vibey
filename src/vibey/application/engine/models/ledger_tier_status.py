# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where one project's ledger stands in its storage tiers (vibey#114)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LedgerTierStatus:
    standard_n: int | None
    segment_records: int
    codec: str
    latest_seq: int
    segments: int
    sealed_through: int
    plaintext_bytes: int
    stored_bytes: int
    archive_bucket: str
    # None: no blob surface is configured, so the archive was not looked at.
    archived_through: int | None

    @property
    def unsealed(self) -> int:
        return max(self.latest_seq - self.sealed_through, 0)
