# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each surface operation made for a project, written to that project's ledger (7.c, 8.g).

What was redacted is listed in the event. Nothing here raises: the operation has
already happened, and failing its delivery would run it again.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from uuid import UUID

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.redaction import Redaction
from vibey.domain.engine.models.redaction_class import RedactionClass
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)


class SurfaceLedgerRecorder(SurfaceLedgerRecorderInterface):
    def __init__(
        self,
        *,
        ledger: PostgresLedgerRepositoryInterface,
        projects: ProjectRepositoryInterface,
        clock: ClockInterface,
        logger: LoggerInterface,
        correlation: DeliveryCorrelationInterface | None = None,
        redactor: SurfaceRequestRedactorInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._projects = projects
        self._clock = clock
        self._logger = logger
        self._correlation = correlation or DeliveryCorrelation()
        self._redactor = redactor or SurfaceRequestRedactor()
        self._catalogue = catalogue or SurfaceCatalogue()

    async def record_outcome(
        self, request: SurfaceRequest, outcome: OperationOutcome, *, instance: str
    ) -> bool:
        async def payload() -> dict[str, object]:
            args, result, redactions, protected = self._redacted(
                request.surface, request.operation, request.args, outcome.result
            )
            return {
                "surface": request.surface.value,
                "operation": request.operation,
                "op_id": request.op_id,
                "request_id": request.request_id,
                "status": outcome.status.value,
                "replayed": outcome.replayed,
                "attempts": outcome.attempts,
                "instance": instance,
                "detail": self._safe_detail(outcome.detail, protected, redactions),
                "args": args,
                "result": result,
                "redactions": self._listed(redactions),
                "wait_ms": self._milliseconds(request.requested_at, outcome.started_at),
                "service_ms": self._milliseconds(outcome.started_at, outcome.finished_at),
            }

        return await self._write(
            EventKind.SURFACE_OPERATION_RECORDED,
            request.caller,
            payload,
            surface=request.surface.value,
            operation=request.operation,
            op_id=request.op_id,
        )

    async def record_parked(self, dead: SurfaceDeadLetter, caller: SurfaceCaller) -> bool:
        async def payload() -> dict[str, object]:
            args, _, redactions, protected = self._redacted(
                dead.surface, dead.operation, dead.request.get("args"), None
            )
            return {
                "surface": dead.surface.value,
                "operation": dead.operation,
                "op_id": dead.op_id,
                "request_id": dead.request_id,
                "reason": dead.reason.value,
                "detail": self._safe_detail(dead.detail, protected, redactions),
                "attempts": dead.attempts,
                "delivery_count": dead.delivery_count,
                "instance": dead.instance,
                "dead_lettered_at": dead.dead_lettered_at.isoformat(),
                "retained": dead.retained,
                "args": args,
                "redactions": self._listed(redactions),
            }

        return await self._write(
            EventKind.SURFACE_OPERATION_PARKED,
            caller,
            payload,
            surface=dead.surface.value,
            operation=dead.operation,
            op_id=dead.op_id,
        )

    async def record_requeued(
        self,
        *,
        surface: str,
        operation: str,
        op_id: str,
        dead_letter_id: UUID,
        new_request_id: str,
        answered_by: str,
        caller: SurfaceCaller,
    ) -> bool:
        async def payload() -> dict[str, object]:
            return {
                "surface": surface,
                "operation": operation,
                "op_id": op_id,
                "dead_letter_id": str(dead_letter_id),
                "new_request_id": new_request_id,
                "answered_by": answered_by,
            }

        return await self._write(
            EventKind.SURFACE_OPERATION_REQUEUED,
            caller,
            payload,
            surface=surface,
            operation=operation,
            op_id=op_id,
        )

    async def _write(
        self,
        kind: EventKind,
        caller: SurfaceCaller,
        build: Callable[[], Awaitable[dict[str, object]]],
        *,
        surface: str,
        operation: str,
        op_id: str,
    ) -> bool:
        named = {"surface": surface, "operation": operation, "op_id": op_id}
        project_id = caller.project_id
        if project_id is None:
            # The ledger is project-scoped: there is nowhere to write this one yet.
            self._logger.debug("surface.operation.unledgered", **named)
            return False
        try:
            project = await self._projects.get(project_id)
            if project is None or not isinstance(project.phase, Phase):
                reason = "unknown project" if project is None else "unknown phase"
                self._logger.warning("surface.operation.unledgered", reason=reason, **named)
                return False
            payload = await build()
            await self._ledger.append(
                LedgerEventDraft(
                    project_id=project_id,
                    cycle=project.cycle,
                    phase=project.phase,
                    kind=kind,
                    engine_id=None,
                    job_id=caller.job_id,
                    causation_id=None,
                    correlation_id=self._correlation.for_project(project_id).value,
                    provenance=Provenance.TRUSTED,
                    produced_at=self._clock.now(),
                    payload=payload,
                    digest=Ledger.digest_event(payload),
                )
            )
        except Exception as exc:
            self._logger.error("surface.ledger_failed", error=type(exc).__name__, **named)
            return False
        return True

    def _redacted(
        self, surface: SurfaceName, operation: str, args: object, result: object
    ) -> tuple[object, object, list[Redaction], tuple[str, ...]]:
        """The arguments and result as they may be written, what was replaced, and
        the text that must not appear anywhere else in the event."""
        given: Mapping[str, object] = args if isinstance(args, Mapping) else {}
        try:
            spec = self._catalogue.get(surface, operation)
            redacted = self._redactor.for_ledger(spec, given)
            shown, replaced = self._redactor.result_for_ledger(spec, result)
        except (KeyError, ValueError):
            # A malformed request cannot be redacted field by field, so none of it
            # is written: only its digest, and the fact that it was withheld.
            whole = [Redaction("args", RedactionClass.SENSITIVE)]
            texts = tuple(v for v in given.values() if isinstance(v, str) and v)
            return self._redactor.digest(dict(given)), None, whole, texts
        secret = {param.name for param in spec.params if param.sensitive or param.personal}
        protected = tuple(v for k, v in given.items() if k in secret and isinstance(v, str) and v)
        return dict(redacted.args), shown, [*redacted.redactions, *replaced], protected

    def _safe_detail(
        self, detail: str, protected: tuple[str, ...], redactions: list[Redaction]
    ) -> str:
        """A backend's error can quote what it was sent; such a detail is withheld."""
        if not any(text in detail for text in protected):
            return detail
        redactions.append(Redaction("detail", RedactionClass.PERSONAL))
        return "[withheld: it repeated a protected argument]"

    def _listed(self, redactions: list[Redaction]) -> list[dict[str, str]]:
        return [{"path": each.path, "class": each.kind.value} for each in redactions]

    def _milliseconds(self, start: datetime | None, end: datetime | None) -> int | None:
        if start is None or end is None:
            return None
        return round((end - start).total_seconds() * 1000)
