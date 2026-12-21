# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Engine-level failover and handback for a vibey project's jobs (ADR-0070).

The same policy as the driver's (`vibey/domain/failover.py`), over the project's own
Postgres ledger and the project's own `HandoffBrief` gate
(`handoff_orchestration.produce_and_verify_handoff`: STRICT x3, FULL_TRANSCRIPT, then
HUMAN):

- `fail_over` -- a paid engine's capacity rejection. The gate runs first; on HUMAN the
  decision is `parked` and nothing is recorded. Otherwise a trusted `EngineFailedOver`
  names the engine that ran out, the target (`[failover] target_engine`), the effort
  (`target_effort`, ULTRA) and when a probe may first run, and the decision carries the
  requirement the next selection must honour: the target's effort, the exhausted engine
  excluded. A second rejection while a failover is active records nothing.
- `record_probe` -- a probe of the exhausted engine, ok or not, as `EngineProbed`.
- `hand_back` -- refused unless an ok probe is recorded after the latest failover
  (sub-doctrine 10.f); then gated again, and `EngineHandedBack` names the engine the work
  returns to.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Final
from uuid import UUID

from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
from vibey.application.engine.services.handoff_outcome import HandoffOutcome
from vibey.application.engine.services.interfaces.brief_producer_interface import (
    BriefProducerInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_failover_service_interface import (
    EngineFailoverServiceInterface,
)
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.handback_refused import HandbackRefused
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.failover import Failover
from vibey.domain.engine.services.failover_status import FailoverStatus
from vibey.domain.engine.services.interfaces.failover_policy_interface import (
    FailoverPolicyInterface,
)
from vibey.domain.engine.services.ledger_ref import LedgerRef


class EngineFailoverService(EngineFailoverServiceInterface):
    """Declared by `interfaces/failover.py::EngineFailoverServiceInterface`."""

    _KINDS: Final = {
        EventKind.ENGINE_FAILED_OVER.value,
        EventKind.ENGINE_PROBED.value,
        EventKind.ENGINE_HANDED_BACK.value,
    }

    def __init__(
        self,
        *,
        settings: FailoverSettings,
        ledger: LedgerReaderInterface,
        store: FailoverEventStoreInterface,
        clock: ClockInterface,
        policy: FailoverPolicyInterface = Failover.failover_policy(),
        gate: Callable[..., Awaitable[HandoffOutcome]] = HandoffOutcome.produce_and_verify_handoff,
    ) -> None:
        self._settings = settings
        self._ledger = ledger
        self._store = store
        self._clock = clock
        self._policy = policy
        self._gate = gate

    async def status(self, project_id: UUID) -> FailoverStatus:
        typed: FailoverStatus = self._policy.status(
            self._records(await self._ledger.all_for_project(project_id))
        )
        return typed

    async def fail_over(
        self,
        project_id: UUID,
        *,
        from_engine: EngineId,
        capacity: EngineCapacity.CapacityState,
        requirement: JobRequirement,
        producer: BriefProducerInterface,
        ref: LedgerRef,
        budget: BudgetSnapshot,
    ) -> EngineFailoverDecision:
        now = self._clock.now()
        plan = self._policy.plan(capacity, now=now, settings=self._settings)
        if plan is None:
            return EngineFailoverDecision("not_capacity")
        target = Engine.engine_id_parser().known(plan.target_engine)
        if target is None:
            raise ValueError(f"[failover] target_engine {plan.target_engine!r} is not an engine")
        events = await self._ledger.all_for_project(project_id)
        if self._policy.status(self._records(events)).active:
            return EngineFailoverDecision("already", next_engine=target)
        outcome = await self._gate(producer=producer, ledger=events, ref=ref, budget=budget)
        if outcome.result.mode is GateMode.HUMAN:
            return EngineFailoverDecision("parked", gate=outcome.result, brief=outcome.brief)
        await self._store.record(
            project_id,
            EventKind.ENGINE_FAILED_OVER,
            {
                "from_engine": from_engine.value,
                "target": target.value,
                "effort": plan.effort.name,
                "cause": plan.cause.value,
                "probe_not_before": plan.probe_not_before.isoformat(),
                "gate_mode": outcome.result.mode.value,
                "gate_attempts": outcome.result.attempts,
            },
            at=now,
        )
        return EngineFailoverDecision(
            "failed_over",
            next_engine=target,
            requirement=JobRequirement(
                effort=plan.effort,
                capabilities=requirement.capabilities,
                excluded=requirement.excluded | {from_engine},
            ),
            gate=outcome.result,
            brief=outcome.brief,
        )

    async def record_probe(
        self, project_id: UUID, *, engine: EngineId, ok: bool, detail: str = ""
    ) -> FailoverStatus:
        await self._store.record(
            project_id,
            EventKind.ENGINE_PROBED,
            {"engine": engine.value, "ok": ok, "detail": detail},
            at=self._clock.now(),
        )
        return await self.status(project_id)

    async def hand_back(
        self,
        project_id: UUID,
        *,
        producer: BriefProducerInterface,
        ref: LedgerRef,
        budget: BudgetSnapshot,
    ) -> EngineFailoverDecision:
        events = await self._ledger.all_for_project(project_id)
        status = self._policy.status(self._records(events))
        if not status.may_hand_back or status.failover is None or status.probe_ok is None:
            raise HandbackRefused(
                f"project {project_id}: no successful probe is recorded after the failover"
            )
        back = Engine.engine_id_parser().known(str(status.failover.payload.get("from_engine", "")))
        if back is None:
            raise HandbackRefused(f"project {project_id}: the failover names no known engine")
        outcome = await self._gate(producer=producer, ledger=events, ref=ref, budget=budget)
        if outcome.result.mode is GateMode.HUMAN:
            return EngineFailoverDecision("parked", gate=outcome.result, brief=outcome.brief)
        await self._store.record(
            project_id,
            EventKind.ENGINE_HANDED_BACK,
            {
                "to_engine": back.value,
                "probe_at": status.probe_ok.at.isoformat(),
                "gate_mode": outcome.result.mode.value,
                "gate_attempts": outcome.result.attempts,
            },
            at=self._clock.now(),
        )
        return EngineFailoverDecision(
            "handed_back", next_engine=back, gate=outcome.result, brief=outcome.brief
        )

    def _records(self, events: Sequence[LedgerEvent]) -> tuple[FailoverRecord, ...]:
        return self._policy.read_rows(
            [
                {
                    "kind": str(event.kind),
                    "at": event.produced_at.isoformat(),
                    "payload": event.payload,
                    "trusted": event.provenance is Provenance.TRUSTED,
                }
                for event in events
                if str(event.kind) in EngineFailoverService._KINDS
            ]
        )
