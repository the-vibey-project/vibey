# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sealed-segment store the tests use: the in-memory one, plus an armed fault (vibey#776)."""

from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.infrastructure.engine.repositories.in_memory_ledger_segment_store import (
    InMemoryLedgerSegmentStore,
)


class FaultableLedgerSegmentStore(InMemoryLedgerSegmentStore):
    def __init__(self) -> None:
        super().__init__()
        self._fail_next: BaseException | None = None

    def fail_next_put(self, exc: BaseException) -> None:
        """Make the next `put_segment` raise `exc` and store nothing."""
        self._fail_next = exc

    def stored(self) -> tuple[tuple[int, int, str], ...]:
        """Every held segment as (first_seq, last_seq, digest), readable without a loop."""
        return tuple(
            (held.first_seq, held.last_seq, held.digest)
            for by_first in self._segments.values()
            for held in by_first.values()
        )

    async def put_segment(self, segment: LedgerSegmentInterface) -> None:
        failure, self._fail_next = self._fail_next, None
        if failure is not None:
            raise failure
        await super().put_segment(segment)
