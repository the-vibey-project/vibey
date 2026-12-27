# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An operation its backend cannot deduplicate, run once or parked (ADR-0047 §8).

A row records the intent before the effect and the result after it. A delivery that
finds an intent with no result cannot know whether the effect happened, so it parks
and asks a person rather than sending again.
"""

from __future__ import annotations

from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (
    PostgresSurfaceOperationRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_guarded_executor_interface import (
    SurfaceGuardedExecutorInterface,
)


class SurfaceGuardedExecutor(SurfaceGuardedExecutorInterface):
    """Wraps the executor that reaches the backend. Its only state is in the store."""

    def __init__(
        self,
        *,
        operations: PostgresSurfaceOperationRepositoryInterface,
        handler: SurfaceExecutorInterface,
        instance: str,
        redactor: SurfaceRequestRedactorInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._operations = operations
        self._handler = handler
        self._instance = instance
        self._redactor = redactor or SurfaceRequestRedactor()
        self._catalogue = catalogue or SurfaceCatalogue()

    def digest(self, request: SurfaceRequest) -> str:
        spec = self._catalogue.get(request.surface, request.operation)
        return self._redactor.request_digest(spec, request.args)

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        spec = self._catalogue.get(request.surface, request.operation)
        if spec.idempotency is not IdempotencyClass.GUARDED:
            raise ValueError(f"{request.operation} is not a guarded operation")
        digest = self.digest(request)
        surface, op_id = request.surface.value, request.op_id
        # Every way round the loop follows a write another delivery won, so the row
        # it reads next has moved on.
        while True:
            row = await self._operations.get(surface, op_id)
            if row is None:
                if await self._operations.start(
                    surface=surface,
                    op_id=op_id,
                    operation=request.operation,
                    request_digest=digest,
                    request_id=request.request_id,
                    instance=self._instance,
                ):
                    return await self._run(request)
                continue
            if row.request_digest != digest:
                return OperationOutcome(
                    ReplyStatus.REJECTED,
                    detail="idempotency key reused with different arguments",
                    dead_reason=DeadLetterReason.KEY_REUSED,
                )
            if row.state is SurfaceOperationState.DONE:
                return OperationOutcome(
                    ReplyStatus.OK,
                    result=row.result,
                    replayed=True,
                    detail="answered from the record of the first delivery",
                )
            if row.state is SurfaceOperationState.STARTED:
                # A grant does not override this: the first attempt may still be running.
                detail = "an earlier delivery began and never finished; the outcome is unknown"
                # Only while it is still `started`: a result recorded meanwhile stands.
                if await self._operations.finish(
                    surface=surface,
                    op_id=op_id,
                    state=SurfaceOperationState.PARKED,
                    detail=detail,
                    expected=SurfaceOperationState.STARTED,
                ):
                    return OperationOutcome(
                        ReplyStatus.PARKED,
                        detail=detail,
                        dead_reason=DeadLetterReason.OUTCOME_UNKNOWN,
                    )
                continue
            if row.state is SurfaceOperationState.PARKED and not request.grant:
                # No dead reason: it was recorded when it was parked.
                return OperationOutcome(
                    ReplyStatus.PARKED,
                    detail="parked earlier; a person must grant it (vibey surface requeue)",
                )
            if await self._operations.restart(
                surface=surface,
                op_id=op_id,
                request_id=request.request_id,
                instance=self._instance,
            ):
                return await self._run(request)

    async def _run(self, request: SurfaceRequest) -> OperationOutcome:
        """Run the effect and record it. Anything raised leaves the row `started`."""
        outcome = await self._handler.execute(request)
        state = {
            ReplyStatus.OK: SurfaceOperationState.DONE,
            ReplyStatus.PARKED: SurfaceOperationState.PARKED,
        }.get(outcome.status, SurfaceOperationState.FAILED)
        await self._operations.finish(
            surface=request.surface.value,
            op_id=request.op_id,
            state=state,
            result=outcome.result,
            detail=outcome.detail,
        )
        return outcome
