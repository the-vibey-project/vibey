# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A ledger search, as a value that cannot be built invalid.

Sub-doctrine 7.a (the searchable ledger) says anyone can search the ledger by
record id, content hash, actor, time range, record kind and free text over the
payload. This module is the pure half of that: what a searcher asks for, checked
before anything touches storage, plus the two small vocabularies a searcher types
by hand -- who did it (an actor label) and what happened (an event kind label).
The storage half compiles a `LedgerQuery` to one parameterised statement
(`infrastructure/db/ledger_search_repository.py`).

Two facts about the ledger shape the query:

- **A digest names a payload, not a record.** `event.digest` is the SHA-256 of the
  canonical payload only (`domain/ledger.py::digest_event`), so two events with the
  same payload -- `{}` is common -- share a digest. A digest search therefore
  returns a set, and a record is identified by its `event_id`, never its digest.
- **"Actor" is not a column.** Who did something is recorded two ways today: the
  engine that produced it (`engine_id`, `NULL` when vibey wrote the event on its own
  account) and the trust class it arrived with (`provenance`). An actor label
  resolves to exactly one of those three readings (`ActorResolver`).
"""

from __future__ import annotations

import functools
import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar
from uuid import UUID

from vibey.domain.engine.models.actor import Actor
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.services.event_kind_resolver import EventKindResolver
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.domain.engine.services.ledger import LedgerEventKind

if TYPE_CHECKING:
    from vibey.domain.engine.services.actor_resolver import ActorResolver


@dataclass(frozen=True, slots=True)
class LedgerQuery(LedgerQueryInterface):
    """What to look for in one project's ledger. Every criterion is optional and
    they combine with AND; no criterion at all means "the latest `limit` events".

    `since` is inclusive and `until` exclusive -- the half-open window, so two
    adjacent windows never both claim an event produced on their shared edge.
    Both must carry a timezone: a naive bound would be read in whatever zone the
    reading machine is in, and the same query would mean different things on two
    machines.
    """

    DEFAULT_SEARCH_LIMIT: ClassVar = 50

    """How many events a search returns when the searcher does not say. The same
default `vibey ledger show` uses, so the two commands answer alike."""

    SELF_ACTOR: ClassVar = "vibey"

    """The actor label for events vibey wrote on its own account (`engine_id IS NULL`).
A deployment that wants another word passes one to `ActorResolver` (ADR-0018)."""

    DIGEST_HEX_LENGTH: ClassVar = hashlib.sha256().digest_size * 2

    """The length of a full ledger digest in hex. Derived from the algorithm
`digest_event` uses rather than written as 64, so the two cannot disagree."""

    _HEX_DIGITS: ClassVar = frozenset("0123456789abcdef")

    @classmethod
    @functools.cache
    def actors(cls) -> ActorResolver:
        from vibey.domain.engine.services.actor_resolver import ActorResolver

        return ActorResolver()

    """The default resolver. Stateless beyond its self label, so one instance serves."""

    @classmethod
    @functools.cache
    def event_kinds(cls) -> EventKindResolver:
        return EventKindResolver()

    """The default kind resolver. Stateless, so one instance serves."""

    event_id: UUID | None = None
    digest: str | None = None
    actor: Actor | None = None
    since: datetime | None = None
    until: datetime | None = None
    kinds: frozenset[LedgerEventKind] = frozenset()
    text: str | None = None
    limit: int = DEFAULT_SEARCH_LIMIT

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise InvalidLedgerQuery(f"limit must be at least 1, got {self.limit}")
        if self.digest is not None:
            # Frozen, so the normalised digest goes in through object.__setattr__ --
            # the one sanctioned way to finish constructing a frozen dataclass.
            object.__setattr__(self, "digest", self._normalised_digest(self.digest))
        for name, bound in (("since", self.since), ("until", self.until)):
            if bound is not None and bound.utcoffset() is None:
                raise InvalidLedgerQuery(f"{name} must carry a timezone, got {bound.isoformat()}")
        if self.since is not None and self.until is not None and self.since >= self.until:
            raise InvalidLedgerQuery(
                f"since ({self.since.isoformat()}) must be before until "
                f"({self.until.isoformat()}); the window is empty"
            )
        if self.text == "":
            raise InvalidLedgerQuery("text must not be empty; an empty needle matches everything")

    @staticmethod
    def _normalised_digest(digest: str) -> str:
        value = digest.strip().lower()
        if len(value) != LedgerQuery.DIGEST_HEX_LENGTH or not set(value) <= LedgerQuery._HEX_DIGITS:
            raise InvalidLedgerQuery(
                f"digest must be a full {LedgerQuery.DIGEST_HEX_LENGTH}-character hex SHA-256, got {digest!r}"
            )
        return value
