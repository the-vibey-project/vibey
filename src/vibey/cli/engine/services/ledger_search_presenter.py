# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Iterable
from uuid import UUID

from vibey.cli.engine.services.interfaces.ledger_search_presenter_interface import (
    LedgerSearchPresenterInterface,
)
from vibey.cli.engine.services.ledger_search_support import LedgerSearchSupport
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_search_result import (
    LedgerSearchResult,
)
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.ledger import LedgerEventKind


class LedgerSearchPresenter(LedgerSearchPresenterInterface):
    """Renders a result as lines for a person, or as JSON for a program."""

    def __init__(self, digest_width: int = LedgerSearchSupport.DEFAULT_DIGEST_WIDTH) -> None:
        self._digest_width = digest_width

    def human(self, result: LedgerSearchResult) -> list[str]:
        if not result.events:
            return ["no events match"]
        lines = [self._line(event) for event in result.events]
        count = len(result.events)
        if result.truncated:
            lines.append(
                f"showing the latest {count}; older matches were left out -- "
                "narrow the search or raise --limit"
            )
        else:
            lines.append(f"{count} matching event{'' if count == 1 else 's'}")
        return lines

    def machine(self, project_id: UUID, result: LedgerSearchResult) -> str:
        document = {
            "project_id": str(project_id),
            "truncated": result.truncated,
            "events": [self.record(event) for event in result.events],
        }
        return json.dumps(document, indent=2, default=str)

    def events_json(self, project_id: UUID, events: Iterable[LedgerEvent]) -> str:
        document = {
            "project_id": str(project_id),
            "events": [self.record(event) for event in events],
        }
        return json.dumps(document, indent=2, default=str)

    def kind_notes(self, kinds: Iterable[LedgerEventKind]) -> list[str]:
        unrecognized = sorted(k.value for k in kinds if isinstance(k, UnrecognizedEventKind))
        return [
            f"note: {value!r} is not an event kind this vibey knows; matching it exactly "
            "as written (a newer vibey may have recorded it)"
            for value in unrecognized
        ]

    def _line(self, event: LedgerEvent) -> str:
        stamp = event.produced_at.strftime("%Y-%m-%d %H:%M:%S")
        engine = f" [{event.engine_id.value}]" if event.engine_id is not None else ""
        # A phase a newer vibey wrote (vibey#287) has no member name; its stored
        # text is what the operator can search for, so that is what is shown.
        phase = event.phase.name if isinstance(event.phase, Phase) else event.phase.value
        return (
            f"#{event.seq:<4} {stamp} [{phase}] {event.kind.value}{engine} "
            f"id={event.event_id} digest={event.digest[: self._digest_width]}"
        )

    @staticmethod
    def record(event: LedgerEvent) -> dict[str, object]:
        return {
            "event_id": str(event.event_id),
            "project_id": str(event.project_id),
            "seq": event.seq,
            "cycle": event.cycle,
            "phase": event.phase.value,
            "kind": event.kind.value,
            "engine_id": event.engine_id.value if event.engine_id is not None else None,
            "job_id": str(event.job_id) if event.job_id is not None else None,
            "causation_id": str(event.causation_id) if event.causation_id is not None else None,
            "correlation_id": str(event.correlation_id),
            "provenance": event.provenance.value,
            "produced_at": event.produced_at.isoformat(),
            "digest": event.digest,
            "payload": event.payload,
        }
