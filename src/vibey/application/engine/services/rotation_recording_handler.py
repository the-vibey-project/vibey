# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import math
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
)
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.application.engine.services.interfaces.rotation_recording_handler_interface import (
    RotationRecordingHandlerInterface,
)
from vibey.application.engine.services.interfaces.spend_metering_ledger_interface import (
    SpendMeteringLedgerInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass


class RotationRecordingHandler(RotationRecordingHandlerInterface):
    """Feeds the selected engine's outcome back into its health record.

    Success closes the circuit; a capacity Defer records a rejection whose
    probe deadline is the Defer's own retry_at (vibey's scheduling state,
    not a fabricated vendor payload) -- opening the circuit is what makes
    the next claim's selection rotate to a different engine. An ENGINE-class
    Failure is recorded as one, which opens the circuit at the failure
    policy's threshold; WORK and VIBEY failures are the code's or vibey's
    fault, never the engine's, and record nothing.

    With a ``meter`` -- the ``SpendMeteringLedger`` the inner handler writes
    through -- the job's spend is charged to the engine however the job
    ends, including when the handler raises: the money was spent either way.
    """

    def __init__(
        self,
        *,
        inner: JobHandlerInterface,
        health: EngineHealthService,
        project_id: UUID,
        engine_id: EngineId,
        meter: SpendMeteringLedgerInterface | None = None,
        failover: EngineFailoverCoordinatorInterface | None = None,
    ) -> None:
        self._inner = inner
        self._health = health
        self._project_id = project_id
        self._engine_id = engine_id
        self._meter = meter
        # Engine failover (ADR-0070). None is today's handling, unconditionally.
        self._failover = failover

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        try:
            outcome = await self._inner.handle(job)
        finally:
            await self._charge_spend()
        if isinstance(outcome, Success):
            await self._health.record_success(self._project_id, self._engine_id)
        elif isinstance(outcome, Defer) and outcome.capacity:
            # Only capacity-classed Defers open the circuit. Caught live:
            # verify-repair waits are also Defers, and recording them as
            # rejections opened both engines' circuits and stalled the
            # project on "No engines meet requirements".
            #
            # The real capacity_state (when the runner carried it through)
            # wins over the WindowExhausted fallback: an auth_failed /
            # AuthenticationFailed rejection must open the circuit with
            # neither resets_at nor probe_next_at, so the next selection
            # rotates to a different engine instead of re-queuing the same
            # Forbidden loop. credits_exhausted maps to CreditsExhausted
            # (no resets_at — a credits balance has no clock); anything
            # else falls back to the pre-existing WindowExhausted(resets_at).
            capacity = EngineSelection._capacity_state_from_defer(outcome)
            await self._health.record_capacity_rejection(
                self._project_id, self._engine_id, capacity
            )
            if self._failover is not None:
                # After the circuit is open, so the project rotates whatever the failover
                # says. A failover that is recorded (or already active) leaves the Defer:
                # the next claim is confined to its target. One whose no-loss gate ended in
                # HUMAN is a gate, never a worker waiting on a person (CLAUDE.md).
                reaction = await self._failover.on_capacity_rejection(
                    job, engine_id=self._engine_id, capacity=capacity
                )
                if reaction.gate is not None:
                    return Park(reaction.gate)
        elif isinstance(outcome, Failure) and outcome.failure_class is FailureClass.ENGINE:
            await self._health.record_failure(self._project_id, self._engine_id)
        return outcome

    async def _charge_spend(self) -> None:
        """Charge the meter's total to the engine, if there is anything to
        charge. A total that is not a finite positive number is skipped
        rather than refused: this runs in a ``finally``, and raising here
        would replace the handler's own exception with a bookkeeping one."""
        if self._meter is None:
            return
        dollars = self._meter.dollars
        if math.isfinite(dollars) and dollars > 0:
            await self._health.record_spend(self._project_id, self._engine_id, dollars)
