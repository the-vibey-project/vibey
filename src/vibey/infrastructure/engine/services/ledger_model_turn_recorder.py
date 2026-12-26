# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_model_turn_recorder_interface import (
    LedgerModelTurnRecorderInterface,
)


class LedgerModelTurnRecorder(LedgerModelTurnRecorderInterface):
    """Each direct call to a local model, as `TurnRequested` and `TurnCompleted` on one
    project's ledger (7.c, 8.g).

    The provider ports carry no project, so a recorder is bound to one when it is built.
    It reads that project's cycle and phase at each request, never at wiring time, so a
    long-running worker files each turn under the phase it happened in; the completion
    keeps its request's cycle and phase. Every event says `"path": "direct"`. A call
    routed through a loop is recorded by the loop's own events and must never be given
    this recorder as well. A local model costs no dollars, and the completion says so.
    """

    def __init__(
        self,
        *,
        ledger: PostgresLedgerRepositoryInterface,
        projects: ProjectStoreInterface,
        project_id: UUID,
        engine_id: EngineId | None,
        correlation: DeliveryCorrelationInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._projects = projects
        self._project_id = project_id
        self._engine_id = engine_id
        self._correlation = correlation or DeliveryCorrelation()
        #: turn id -> the cycle, phase and event id of its request.
        self._open: dict[UUID, tuple[int, Phase, UUID]] = {}

    async def requested(self, start: ModelTurnStart) -> None:
        project = await self._projects.get(self._project_id)
        if project is None:
            raise LookupError(f"model turn for unknown project {self._project_id}")
        if not isinstance(project.phase, Phase):
            raise ValueError(
                f"project {self._project_id} is in phase {project.phase.value!r}, which this "
                "vibey does not know; it will not ledger a turn in it"
            )
        event = await self._ledger.append(
            self._draft(
                EventKind.TURN_REQUESTED,
                cycle=project.cycle,
                phase=project.phase,
                causation_id=None,
                produced_at=start.started_at,
                payload={
                    "turn_id": str(start.turn_id),
                    "model": start.model,
                    "endpoint": self._public_endpoint(start.endpoint),
                    "prompt_chars": start.prompt_chars,
                    "num_ctx": start.num_ctx,
                    "answer_keys": list(start.answer_keys),
                    "started_at": start.started_at.isoformat(),
                    "path": "direct",
                },
            )
        )
        self._open[start.turn_id] = (project.cycle, project.phase, event.event_id)

    async def completed(self, end: ModelTurnEnd) -> None:
        start = end.start
        opened = self._open.get(start.turn_id)
        if opened is None:
            raise LookupError(f"turn {start.turn_id} completed but was never requested")
        cycle, phase, request_id = opened
        error = end.error
        if error is not None:
            error = error.replace(start.endpoint, self._public_endpoint(start.endpoint))
        await self._ledger.append(
            self._draft(
                EventKind.TURN_COMPLETED,
                cycle=cycle,
                phase=phase,
                causation_id=request_id,
                produced_at=end.ended_at,
                payload={
                    "turn_id": str(start.turn_id),
                    "model": start.model,
                    "input_tokens": end.input_tokens,
                    "output_tokens": end.output_tokens,
                    "started_at": start.started_at.isoformat(),
                    "ended_at": end.ended_at.isoformat(),
                    "duration_ms": round((end.ended_at - start.started_at).total_seconds() * 1000),
                    "server_timings": dict(end.server_timings),
                    "attempts": end.attempts,
                    "cost_usd": 0.0,
                    "outcome": "ok" if error is None else "error",
                    "error": error,
                    "path": "direct",
                },
            )
        )
        # Only once it is on the ledger: a failed append can be tried again.
        del self._open[start.turn_id]

    def _draft(
        self,
        kind: EventKind,
        *,
        cycle: int,
        phase: Phase,
        causation_id: UUID | None,
        produced_at: datetime,
        payload: dict[str, object],
    ) -> LedgerEventDraft:
        return LedgerEventDraft(
            project_id=self._project_id,
            cycle=cycle,
            phase=phase,
            kind=kind,
            engine_id=self._engine_id,
            job_id=None,
            causation_id=causation_id,
            correlation_id=self._correlation.for_project(self._project_id).value,
            provenance=Provenance.AGENT,
            produced_at=produced_at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    @staticmethod
    def _public_endpoint(endpoint: str) -> str:
        """The endpoint without userinfo or a query: either can carry a credential, the
        redactor does not know a URL's, and the ledger is append-only."""
        parts = urlsplit(endpoint)
        return urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1], parts.path, "", ""))
