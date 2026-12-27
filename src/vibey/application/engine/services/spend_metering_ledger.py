# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from contextlib import suppress
from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.spend_metering_ledger_interface import (
    SpendMeteringLedgerInterface,
)
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.interfaces.ledger_spend_rule_interface import (
    LedgerSpendRuleInterface,
)
from vibey.domain.engine.services.phase_timing import PhaseTiming


class SpendMeteringLedger(SpendMeteringLedgerInterface):
    """A ``BuildLedger`` that meters the spend recorded through it.

    Declared by ``interfaces/ledger.py::SpendMeteringLedgerInterface``. Every
    event goes to the wrapped ledger first and unchanged; only once that write
    has returned is the event's spend -- by ``LedgerSpendRule``, the same rule
    the budget brake sums (ADR-0017) -- added to ``dollars``. So the meter
    never counts an event the ledger did not take, and it never keeps a
    second opinion of what a dollar is.

    Build one per job. ``dollars`` is then that job's engine session spend,
    which is what ``RotationRecordingHandler`` charges to the engine.
    """

    def __init__(
        self,
        inner: BuildLedgerInterface,
        *,
        spend_rule: LedgerSpendRuleInterface = PhaseTiming.ledger_spend_rule(),
        metrics: TelemetryMetricsInterface | None = None,
    ) -> None:
        self._inner = inner
        self._spend_rule = spend_rule
        self._metrics = metrics
        self._dollars = 0.0

    @property
    def dollars(self) -> float:
        return self._dollars

    async def record(
        self,
        *,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        engine_id: EngineId | None,
        correlation_id: UUID,
        causation_id: UUID | None = None,
        event: EngineEvent,
    ) -> None:
        await self._inner.record(
            project_id=project_id,
            cycle=cycle,
            job_id=job_id,
            engine_id=engine_id,
            correlation_id=correlation_id,
            causation_id=causation_id,
            event=event,
        )
        spend = self._spend_rule.spend_of_payload(event.kind, event.payload)
        if spend is not None:
            self._dollars += spend.dollars
            if self._metrics is not None:
                with suppress(Exception):
                    self._metrics.record_cost_spend(
                        project_id,
                        cycle,
                        Phase.BUILD,
                        engine_id or "unknown",
                        spend.dollars,
                    )
