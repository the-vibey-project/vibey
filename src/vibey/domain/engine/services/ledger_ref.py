# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_ref_interface import LedgerRefInterface
from vibey.domain.engine.services.ledger import Ledger


@dataclass(frozen=True, slots=True)
class LedgerRef(LedgerRefInterface):
    uri: str
    from_seq: int
    to_seq: int
    event_count: int
    digest: str

    @classmethod
    def covering(cls, events: Sequence[LedgerEvent], *, uri: str) -> "LedgerRef":
        """The reference to exactly these events -- what rule R6 recomputes and compares:
        the first and last sequence number, how many, and their digest. An empty range is
        zeros over the empty digest."""
        ordered = sorted(events, key=lambda event: event.seq)
        if not ordered:
            return cls(uri=uri, from_seq=0, to_seq=0, event_count=0, digest=Ledger.digest_range(()))
        return cls(
            uri=uri,
            from_seq=ordered[0].seq,
            to_seq=ordered[-1].seq,
            event_count=len(ordered),
            digest=Ledger.digest_range(ordered),
        )
