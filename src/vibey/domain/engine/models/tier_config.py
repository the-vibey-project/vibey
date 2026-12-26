# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pure configuration values for ledger storage tiers (#114)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TierConfig:
    """How a project's ledger ages through the storage tiers (vibey#114).

    The newest ``standard_n`` records stay raw -- at least one, so the working set is
    never decompressed and the newest seq is always read from the raw table. The next
    ``mid_tier_n`` are kept compressed. ``archive_tier`` keeps everything since
    inception as archive segments (on unless turned off). ``archival_node`` makes this
    deployment an archival node, which holds the complete archive and serves history
    other nodes compacted away: opt-in, off unless turned on, and only with the archive
    tier.
    """

    standard_n: int
    mid_tier_n: int
    archive_tier: bool = True
    archival_node: bool = False

    def __post_init__(self) -> None:
        if self.standard_n < 0 or self.mid_tier_n < 0:
            raise ValueError("ledger tier retention counts cannot be negative")
        if self.standard_n < 1:
            raise ValueError(
                "the standard tier keeps at least one raw record: standard_n must be >= 1"
            )
        if self.archival_node and not self.archive_tier:
            raise ValueError(
                "an archival node holds the archive tier: archival_node requires archive_tier"
            )
