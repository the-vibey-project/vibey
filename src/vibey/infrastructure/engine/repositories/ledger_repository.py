# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.ledger_repository_interface import (
    LedgerRepositoryInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.connection_event_appender import (
        ConnectionEventAppender,
    )


class LedgerRepository(LedgerRepositoryInterface):
    """The append-only event ledger, backed by the append_event() Postgres
    function (migrations/0002_event.sql) which claims a gapless per-project seq
    inside the same transaction as the insert -- the property rule R6 of the
    no-loss gate depends on."""

    @classmethod
    @functools.cache
    def event_rows(cls) -> EventRowMapper:
        return EventRowMapper()

    """The one row mapper every reader shares. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def default_event_appender(cls) -> ConnectionEventAppender:
        from vibey.infrastructure.engine.repositories.connection_event_appender import (
            ConnectionEventAppender,
        )

        return ConnectionEventAppender()

    """The one appender everything gets unless a caller substitutes one.

A module-level instance rather than a call in a default argument so the seam
is a plain keyword default: injecting costs the caller nothing, adds no
branch to cover, and the class carries no state, so one shared instance is
the same object every construction would have produced anyway.
"""

    @staticmethod
    def to_drafts(events: Sequence[LedgerEvent]) -> tuple[LedgerEventDraft, ...]:
        """Round-trips persisted events back into drafts, for tests that need
        to re-append a fixture range.

        Raises `ValueError` for an event carrying a kind (vibey#275), a phase, an
        engine id or a provenance (vibey#287) this vibey does not know: re-appending it
        would be vibey writing a value it cannot vouch for, and writers stay strict.
        """
        drafts: list[LedgerEventDraft] = []
        for e in events:
            if not isinstance(e.kind, EventKind):
                raise ValueError(
                    f"event seq {e.seq} has kind {e.kind.value!r}, which this vibey does not "
                    "know; it reads such an event but never writes one"
                )
            engine_id = e.engine_id
            if (
                not isinstance(e.phase, Phase)
                or not isinstance(e.provenance, Provenance)
                or isinstance(engine_id, UnrecognizedEngineId)
            ):
                raise ValueError(
                    f"event seq {e.seq} carries a phase, engine id or provenance this vibey "
                    f"does not know (phase {e.phase.value!r}, engine "
                    f"{engine_id.value if engine_id is not None else None!r}, provenance "
                    f"{e.provenance.value!r}); it reads such an event but never writes one"
                )
            drafts.append(
                LedgerEventDraft(
                    project_id=e.project_id,
                    cycle=e.cycle,
                    phase=e.phase,
                    kind=e.kind,
                    engine_id=engine_id,
                    job_id=e.job_id,
                    causation_id=e.causation_id,
                    correlation_id=e.correlation_id,
                    provenance=e.provenance,
                    produced_at=e.produced_at,
                    payload=dict(e.payload),
                    digest=e.digest,
                )
            )
        return tuple(drafts)
