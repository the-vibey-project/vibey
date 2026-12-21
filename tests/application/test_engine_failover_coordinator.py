# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine failover's gate inputs, its reaction to a capacity rejection and the
restriction it puts on selection (ADR-0070)."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from tests.application.fakes import make_job
from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
from vibey.application.engine.contracts.failover_restriction import FailoverRestriction
from vibey.application.engine.models.handoff_materials import HandoffMaterials
from vibey.application.engine.services.engine_failover_coordinator import EngineFailoverCoordinator
from vibey.application.engine.services.engine_failover_guard import EngineFailoverGuard
from vibey.application.engine.services.failover_handoff_gate import FailoverHandoffGate
from vibey.application.engine.services.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_guard_interface import (
    EngineFailoverGuardInterface,
)
from vibey.application.engine.services.interfaces.failover_handoff_gate_interface import (
    FailoverHandoffGateInterface,
)
from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failover_kind import FailoverKind
from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.failover_status import FailoverStatus
from vibey.domain.engine.services.ledger import Ledger as LedgerHost

T0 = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
PROJECT = uuid4()
BRIEF = HandoffBrief("o", (), (), (), (), (), (), (), (), (), (), "next")
POOL = frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.GPTOSSLOOP})
PROBEABLE = frozenset({EngineId.CLAUDELOOP})


@dataclass
class Ledger:
    events: list[LedgerEvent] = field(default_factory=list)
    reads: int = 0

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        self.reads += 1
        return tuple(self.events)

    def add(self, kind: EventKind, payload: Mapping[str, object]) -> None:
        self.events.append(
            LedgerEvent(
                event_id=uuid4(),
                project_id=PROJECT,
                cycle=1,
                phase=Phase.BUILD,
                seq=len(self.events) + 1,
                kind=kind,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=uuid4(),
                provenance=Provenance.TRUSTED,
                produced_at=T0,
                payload=dict(payload),
                digest=LedgerHost.digest_event(dict(payload)),
            )
        )


# ── FailoverHandoffGate ──────────────────────────────────────────────────────


async def test_the_materials_describe_the_whole_ledger_as_it_stands() -> None:
    ledger = Ledger()
    ledger.add(EventKind.BUDGET_SPENT, {"dollars": 1.5, "turns": 2})
    ledger.add(EventKind.BUDGET_SPENT, {"dollars": 0.5, "turns": 1})
    gate = FailoverHandoffGate(ledger=ledger)

    materials = await gate.materials(PROJECT)

    assert materials.events == tuple(ledger.events)
    assert materials.ref.event_count == 2 and materials.ref.digest == LedgerHost.digest_range(
        ledger.events
    )
    assert materials.ref.to_seq == 2
    assert (materials.budget.dollars_spent, materials.budget.turns_spent) == (2.0, 3)
    brief = await materials.producer.produce(attempt=1, mode=GateMode.STRICT, violations=())
    assert isinstance(brief, HandoffBrief)


async def _decide(result: str) -> EngineFailoverDecision:
    return EngineFailoverDecision(result)


async def test_a_decision_that_is_not_parked_is_returned_after_one_call() -> None:
    ledger = Ledger()
    gate = FailoverHandoffGate(ledger=ledger)
    seen: list[HandoffMaterials] = []

    async def call(materials: HandoffMaterials) -> EngineFailoverDecision:
        seen.append(materials)
        return await _decide("failed_over")

    assert (await gate.run(PROJECT, call)).result == "failed_over"
    assert len(seen) == 1


async def test_a_parked_decision_over_an_unmoved_ledger_is_reported_as_parked() -> None:
    gate = FailoverHandoffGate(ledger=Ledger())
    calls = 0

    async def call(materials: HandoffMaterials) -> EngineFailoverDecision:
        nonlocal calls
        calls += 1
        return await _decide("parked")

    assert (await gate.run(PROJECT, call)).result == "parked"
    assert calls == 1


async def test_a_parked_decision_over_a_ledger_that_moved_is_retried_with_fresh_materials() -> None:
    ledger = Ledger()
    ledger.add(EventKind.BUDGET_SPENT, {"dollars": 1.0, "turns": 1})
    gate = FailoverHandoffGate(ledger=ledger)
    seen: list[int] = []

    async def call(materials: HandoffMaterials) -> EngineFailoverDecision:
        seen.append(materials.ref.event_count)
        if len(seen) == 1:
            ledger.add(EventKind.BUDGET_SPENT, {"dollars": 1.0, "turns": 1})  # a racing writer
            return await _decide("parked")
        return await _decide("failed_over")

    assert (await gate.run(PROJECT, call)).result == "failed_over"
    assert seen == [1, 2]


async def test_the_retries_are_bounded_even_when_the_ledger_never_stops_moving() -> None:
    ledger = Ledger()
    gate = FailoverHandoffGate(ledger=ledger, max_attempts=3)
    calls = 0

    async def call(materials: HandoffMaterials) -> EngineFailoverDecision:
        nonlocal calls
        calls += 1
        ledger.add(EventKind.BUDGET_SPENT, {"dollars": 0.0, "turns": 0})
        return await _decide("parked")

    assert (await gate.run(PROJECT, call)).result == "parked"
    assert calls == 3


def test_the_gate_satisfies_its_interface() -> None:
    assert isinstance(FailoverHandoffGate(ledger=Ledger()), FailoverHandoffGateInterface)


# ── EngineFailoverCoordinator ────────────────────────────────────────────────


@dataclass
class Service:
    decision: EngineFailoverDecision = field(default_factory=lambda: EngineFailoverDecision("none"))
    calls: list[dict[str, Any]] = field(default_factory=list)
    active: bool = False

    async def fail_over(self, project_id: UUID, **kwargs: Any) -> EngineFailoverDecision:
        self.calls.append({"project_id": project_id, **kwargs})
        return self.decision

    async def status(self, project_id: UUID) -> FailoverStatus:
        record = FailoverRecord(FailoverKind.FAILED_OVER, T0, {})
        return FailoverStatus(
            active=self.active, failover=record if self.active else None, probe_ok=None
        )


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, Any]]] = []

    def info(self, event: str, **fields: Any) -> None:
        self.lines.append((event, fields))


def _coordinator(
    service: Service,
    *,
    pool: frozenset[EngineId] = POOL,
    probeable: frozenset[EngineId] = PROBEABLE,
    log: Log | None = None,
    **settings: Any,
) -> EngineFailoverCoordinator:
    return EngineFailoverCoordinator(
        service=service,  # type: ignore[arg-type]
        settings=FailoverSettings(**settings),
        gate=FailoverHandoffGate(ledger=Ledger()),
        pool=pool,
        probeable=probeable,
        logger=log,  # type: ignore[arg-type]
    )


JOB = replace(make_job(PROJECT, attempts=1), project_id=PROJECT)


async def _react(
    coordinator: EngineFailoverCoordinator,
    *,
    engine: EngineId = EngineId.CLAUDELOOP,
    capacity: object | None = None,
) -> Any:
    return await coordinator.on_capacity_rejection(
        JOB,
        engine_id=engine,
        capacity=capacity or CreditsExhausted(),  # type: ignore[arg-type]
    )


async def test_a_credits_rejection_from_the_paid_default_asks_the_service_to_fail_over() -> None:
    service = Service(EngineFailoverDecision("failed_over", next_engine=EngineId.GPTOSSLOOP))

    reaction = await _react(_coordinator(service))

    assert reaction.result == "failed_over" and reaction.gate is None
    (call,) = service.calls
    assert call["project_id"] == PROJECT and call["from_engine"] is EngineId.CLAUDELOOP
    assert call["capacity"] == CreditsExhausted()
    assert call["requirement"] == JobRequirement(effort=Effort.LOW)
    assert call["ref"].event_count == 0


async def test_a_window_rejection_is_a_failover_too() -> None:
    service = Service(EngineFailoverDecision("failed_over"))
    reaction = await _react(_coordinator(service), capacity=WindowExhausted())
    assert reaction.result == "failed_over"
    assert service.calls[0]["capacity"] == WindowExhausted()


async def test_an_active_failover_is_reported_not_repeated() -> None:
    reaction = await _react(_coordinator(Service(EngineFailoverDecision("already"))))
    assert reaction.result == "already"


async def test_what_the_policy_plans_no_failover_for_is_not_a_failovers_business() -> None:
    service = Service(EngineFailoverDecision("not_capacity"))
    reaction = await _react(_coordinator(service), capacity=AuthenticationFailed(detail="403"))
    assert reaction.result == "none"
    assert len(service.calls) == 1  # the policy, not this class, says what is capacity


async def test_a_switched_off_failover_never_reaches_the_service() -> None:
    service = Service()
    reaction = await _react(_coordinator(service, enabled=False))
    assert reaction.result == "none" and service.calls == []


async def test_an_engine_no_probe_can_speak_for_is_left_to_rotation() -> None:
    service = Service()
    reaction = await _react(_coordinator(service), engine=EngineId.CODEXLOOP)
    assert reaction.result == "none" and service.calls == []


async def test_a_target_that_is_switched_off_is_skipped_and_the_reason_is_logged() -> None:
    """ADR-0107's default: gptossloop is not in the pool. No failover is recorded and no
    runner is started that the operator never enabled (12.d); rotation proceeds as before."""
    service, log = Service(), Log()
    pool = frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP})

    reaction = await _react(_coordinator(service, pool=pool, log=log))

    assert reaction.result == "skipped" and "gptossloop" in reaction.detail
    assert "not switched on" in reaction.detail
    assert service.calls == []
    ((event, fields),) = log.lines
    assert event == "engine_failover.skipped" and fields["target"] == "gptossloop"


async def test_a_target_that_names_no_engine_is_skipped_too() -> None:
    service = Service()
    reaction = await _react(_coordinator(service, target_engine="no-such-loop"))
    assert reaction.result == "skipped" and service.calls == []


async def test_a_skip_without_a_logger_still_says_why_in_its_detail() -> None:
    reaction = await _react(_coordinator(Service(), pool=frozenset({EngineId.CLAUDELOOP})))
    assert reaction.result == "skipped" and reaction.detail


async def test_a_failover_whose_gate_ends_in_human_becomes_a_gate_not_a_defer() -> None:
    parked = EngineFailoverDecision(
        "parked", gate=GateResult(False, GateMode.HUMAN, 4, (), ()), brief=BRIEF
    )

    reaction = await _react(_coordinator(Service(parked)))

    assert reaction.result == "parked" and reaction.gate is not None
    assert reaction.gate.kind == "failover_gate_failed"
    assert "claudeloop" in reaction.gate.prompt and "gptossloop" in reaction.gate.prompt


def test_the_coordinator_satisfies_its_interface() -> None:
    assert isinstance(_coordinator(Service()), EngineFailoverCoordinatorInterface)


# ── EngineFailoverGuard ──────────────────────────────────────────────────────


async def test_an_active_failover_restricts_selection_to_the_target_at_its_effort() -> None:
    guard = EngineFailoverGuard(service=Service(active=True), settings=FailoverSettings())  # type: ignore[arg-type]
    assert await guard.restriction(PROJECT) == FailoverRestriction(
        EngineId.GPTOSSLOOP, Effort.ULTRA
    )


async def test_no_active_failover_restricts_nothing() -> None:
    guard = EngineFailoverGuard(service=Service(active=False), settings=FailoverSettings())  # type: ignore[arg-type]
    assert await guard.restriction(PROJECT) is None


async def test_a_switched_off_failover_restricts_nothing_even_when_one_is_recorded() -> None:
    guard = EngineFailoverGuard(
        service=Service(active=True),  # type: ignore[arg-type]
        settings=FailoverSettings(enabled=False),
    )
    assert await guard.restriction(PROJECT) is None


async def test_a_target_that_names_no_engine_restricts_nothing() -> None:
    guard = EngineFailoverGuard(
        service=Service(active=True),  # type: ignore[arg-type]
        settings=FailoverSettings(target_engine="no-such-loop"),
    )
    assert await guard.restriction(PROJECT) is None


def test_the_guard_satisfies_its_interface() -> None:
    guard = EngineFailoverGuard(service=Service(), settings=FailoverSettings())  # type: ignore[arg-type]
    assert isinstance(guard, EngineFailoverGuardInterface)
