# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.interfaces.event_kind_resolver_interface import (
    EventKindResolverInterface,
)
from vibey.domain.engine.services.ledger import LedgerEventKind


class EventKindResolver(EventKindResolverInterface):
    """Resolves a typed kind label -- the value or the enum name, any case --
    the way `vibey ledger show --kind` has always read one.

    A label that names no kind this vibey knows is, by default, searched for as
    written (surrounding whitespace dropped, case kept): an `UnrecognizedEventKind`
    that matches the stored text exactly. During a rolling upgrade the ledger holds
    kinds a newer vibey wrote, and an operator on the older CLI must still be able
    to find them (vibey#275). The cost is that a typo finds nothing instead of
    failing, so the CLI says out loud which labels it matched literally. A
    deployment that prefers typos to fail passes `accept_unrecognized=False`
    (ADR-0018). An empty label is refused either way: it names nothing.
    """

    def __init__(self, *, accept_unrecognized: bool = True) -> None:
        self._accept_unrecognized = accept_unrecognized

    @property
    def accepts_unrecognized(self) -> bool:
        """Whether a label naming no known kind is searched for as written."""
        return self._accept_unrecognized

    def resolve(self, label: str) -> LedgerEventKind:
        written = label.strip()
        needle = written.lower()
        for kind in EventKind:
            if needle in (kind.value.lower(), kind.name.lower()):
                return kind
        if written and self._accept_unrecognized:
            return UnrecognizedEventKind(written)
        raise InvalidLedgerQuery(
            f"unknown event kind {label!r}: expected one of "
            + ", ".join(k.value for k in EventKind)
        )
