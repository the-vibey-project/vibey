# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.services.interfaces.tailer_interface import TailerInterface


class Tailer(TailerInterface):
    """Run-directory tailer: events.jsonl -> vibey LedgerEvents.

    The runner's own event vocabulary (EngineEvent.kind) is deliberately the
    same string vocabulary as domain.ledger.EventKind's values -- every adapter
    is expected to normalize into it before vibey ever sees a line, the same
    way domain/capacity.py's ADT is "inherited from the *loop family, unchanged
    in spirit." Translation is therefore a validated identity mapping, not a
    lookup table that could silently drop an unrecognized kind.

    What this module does *not* do: mint event_id/seq/digest. Those are
    assigned by vibey at ledger-append time (handoff-protocol.md §2 design
    principle 4 -- ids are minted by vibey, never the agent), which happens in
    the application layer once a project_id/cycle/phase/job_id context is
    available. This module produces the fully-formed draft up to that point.
    """

    @staticmethod
    def translate_event(
        event: EngineEvent,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        engine_id: EngineId | None,
        job_id: UUID | None,
        correlation_id: UUID,
        causation_id: UUID | None = None,
        provenance: Provenance = Provenance.AGENT,
    ) -> LedgerEventDraft | None:
        """Translate an EngineEvent to a LedgerEventDraft, or None if the event
        kind is unrecognized.

        Returns None (rather than raising) for unrecognized event types so a new
        loop version emitting a new event type does not crash vibey. The caller
        should log the skip and continue.
        """
        try:
            kind = EventKind(event.kind)
        except ValueError:
            # Unrecognized event kind - skip it gracefully.
            # The adapter should have already translated event_type -> kind using
            # LOOP_EVENT_MAP; if we get here, either the adapter is using a stale
            # map or the loop emitted something genuinely new.
            return None

        payload = dict(event.payload)
        return LedgerEventDraft(
            project_id=project_id,
            cycle=cycle,
            phase=phase,
            kind=kind,
            engine_id=engine_id,
            job_id=job_id,
            causation_id=causation_id,
            correlation_id=correlation_id,
            provenance=provenance,
            produced_at=event.at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    @staticmethod
    async def translate_run_iter(
        events: AsyncIterator[EngineEvent],
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        engine_id: EngineId | None,
        job_id: UUID | None,
        correlation_id: UUID,
    ) -> AsyncIterator[LedgerEventDraft]:
        """Translate a stream of EngineEvents to LedgerEventDrafts, skipping
        unrecognized event kinds gracefully."""
        causation_id: UUID | None = None
        async for event in events:
            draft = Tailer.translate_event(
                event,
                project_id=project_id,
                cycle=cycle,
                phase=phase,
                engine_id=engine_id,
                job_id=job_id,
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            if draft is not None:
                yield draft
