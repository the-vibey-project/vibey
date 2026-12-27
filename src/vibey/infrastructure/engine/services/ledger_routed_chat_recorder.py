# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Each sovereign answer is ledgered against the job that asked for it (7.c, #523)."""

from __future__ import annotations

from datetime import UTC, datetime

from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer
from vibey.application.engine.services.interfaces.job_scope_interface import JobScopeInterface
from vibey.application.engine.services.job_scope import JobScope
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_routed_chat_recorder_interface import (
    LedgerRoutedChatRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.structlog_app_logger_interface import (
    StructlogAppLoggerInterface,
)
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger


class LedgerRoutedChatRecorder(LedgerRoutedChatRecorderInterface):
    """Appends one `LoopRouted` event per routed answer. The payload names the route,
    never the question or the answer. With no job to file it under, it says so."""

    def __init__(
        self,
        *,
        ledger: PostgresLedgerRepositoryInterface,
        scope: JobScopeInterface | None = None,
        logger: StructlogAppLoggerInterface | None = None,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._ledger = ledger
        self._scope = scope if scope is not None else JobScope.production()
        self._log = logger if logger is not None else StructlogAppLogger()
        self._correlation = correlation

    async def record(self, request: PinnedChatRequest, answer: RoutedChatAnswer) -> None:
        job = self._scope.current()
        if job is None or not isinstance(job.phase, Phase):
            self._log.warning(
                "sovereign_route_not_ledgered",
                reason="no running job" if job is None else "unknown phase",
                caller=request.caller,
                loop_id=answer.loop_id,
                engine_id=answer.engine_id,
                seat=answer.seat,
                model=answer.model,
                run_id=answer.run_id,
            )
            return
        payload: dict[str, object] = {
            "loop_id": answer.loop_id,
            "engine_id": answer.engine_id,
            "seat": answer.seat,
            "model": answer.model,
            "run_id": answer.run_id,
            "caller": request.caller,
            "model_pin": request.model_pin,
            "num_ctx": request.num_ctx,
        }
        await self._ledger.append(
            LedgerEventDraft(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=job.phase,
                kind=EventKind.LOOP_ROUTED,
                # An engine this vibey does not know stays in the payload only.
                engine_id=Engine.engine_id_parser().known(answer.engine_id),
                job_id=job.id,
                causation_id=None,
                correlation_id=self._correlation.for_project(job.project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
