# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A sealed ledger segment: one verified copy of a contiguous run of one project's events
(vibey#114).

The storage tiers keep older events as segments. A segment names its `codec` -- the whole
encoding of `data`, so a reader knows how to open it -- and carries `digest`, the SHA-256
of `data` exactly as stored. `intact` recomputes that hash, so a segment is checked
without decompressing it. What `data` holds is the codec's business; this value guards
only the range, the codec name and the digest.
"""

from uuid import UUID

from vibey.domain.engine.models.vibey_error import VibeyError


class LedgerSegmentConflict(VibeyError):
    """A different sealed segment already holds part of this seq range.

    An exception type, so it has no interface beside it: a `Protocol` cannot be raised or
    caught, and the seam an error crosses is its type.
    """

    def __init__(self, project_id: UUID, first_seq: int, last_seq: int) -> None:
        self.project_id = project_id
        self.first_seq = first_seq
        self.last_seq = last_seq
        super().__init__(
            f"ledger segment {project_id}:{first_seq}-{last_seq} overlaps a different "
            "sealed segment; a sealed segment is never replaced"
        )
