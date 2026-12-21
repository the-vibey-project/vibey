# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Engine-level failover and handback over a project's ledger (ADR-0070)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
from vibey.application.engine.services.engine_failover_service import EngineFailoverService
from vibey.application.engine.services.handoff_outcome import HandoffOutcome
from vibey.application.engine.services.interfaces.engine_failover_service_interface import (
    EngineFailoverServiceInterface,
)
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handback_refused import HandbackRefused
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.ledger_ref import LedgerRef

T0 = datetime(2026, 9, 25, 18, 0, tzinfo=UTC)
PROJECT = uuid4()
BRIEF = HandoffBrief("o", (), (), (), (), (), (), (), (), (), (), "next")
REF = LedgerRef(uri="u", from_seq=0, to_seq=0, event_count=0, digest="d")
BUDGET = BudgetLedger(turns_spent=0, dollars_spent=0.0, max_turns=None, max_dollars=None)
REQ = JobRequirement(effort=Effort.LOW, excluded=frozenset({EngineId.CODEXLOOP}))


@dataclass
class Clock:
    at: datetime = T0

    def now(self) -> datetime:
        return self.at


@dataclass
class Ledger:
    events: list[LedgerEvent] = field(default_factory=list)

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return tuple(self.events)

    def add(
        self, kind: object, payload: Mapping[str, object], at: datetime, *, trusted: bool = True
    ) -> None:
        self.events.append(
            LedgerEvent(
                event_id=uuid4(),
                project_id=PROJECT,
                cycle=1,
                phase=Phase.BUILD,
                seq=len(self.events) + 1,
                kind=kind,  # type: ignore[arg-type]
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=uuid4(),
                provenance=Provenance.TRUSTED if trusted else Provenance.UNTRUSTED,
                produced_at=at,
                payload=dict(payload),
                digest="x",
            )
        )


@dataclass
class Store:
    ledger: Ledger

    async def record(
        self, project_id: UUID, kind: EventKind, payload: Mapping[str, object], *, at: datetime
    ) -> None:
        self.ledger.add(kind, payload, at)


def _gate(mode: GateMode) -> Any:
    async def gate(**_: object) -> HandoffOutcome:
        return HandoffOutcome(
            result=GateResult(mode is not GateMode.HUMAN, mode, 1, (), ()), brief=BRIEF
        )

    return gate


def _service(
    mode: GateMode = GateMode.STRICT, **settings: Any
) -> tuple[EngineFailoverService, Ledger, Clock]:
    ledger, clock = Ledger(), Clock()
    service = EngineFailoverService(
        settings=FailoverSettings(**settings),
        ledger=ledger,
        store=Store(ledger),
        clock=clock,
        gate=_gate(mode),
    )
    return service, ledger, clock


async def _fail(service: EngineFailoverService, capacity: Any = None) -> EngineFailoverDecision:
    return await service.fail_over(
        PROJECT,
        from_engine=EngineId.CLAUDELOOP,
        capacity=capacity or CreditsExhausted(),
        requirement=REQ,
        producer=None,  # type: ignore[arg-type]
        ref=REF,
        budget=BUDGET,
    )


async def _back(service: EngineFailoverService) -> EngineFailoverDecision:
    return await service.hand_back(PROJECT, producer=None, ref=REF, budget=BUDGET)  # type: ignore[arg-type]


def test_interfaces() -> None:
    service, ledger, _ = _service()
    assert isinstance(service, EngineFailoverServiceInterface)
    assert isinstance(Store(ledger), FailoverEventStoreInterface)


async def test_credits_fail_over_to_gptossloop_at_ultra_with_the_engine_excluded() -> None:
    service, ledger, _ = _service()
    decision = await _fail(service)
    assert decision.result == "failed_over" and decision.next_engine is EngineId.GPTOSSLOOP
    assert decision.requirement == JobRequirement(
        effort=Effort.ULTRA, excluded=frozenset({EngineId.CODEXLOOP, EngineId.CLAUDELOOP})
    )
    assert decision.brief is BRIEF and decision.gate is not None and decision.gate.ok
    (event,) = ledger.events
    assert event.kind is EventKind.ENGINE_FAILED_OVER
    assert event.payload["from_engine"] == "claudeloop" and event.payload["effort"] == "ULTRA"
    assert event.payload["probe_not_before"] == (T0 + timedelta(minutes=30)).isoformat()
    assert (await service.status(PROJECT)).active
    again = await _fail(service, WindowExhausted())
    assert again.result == "already" and len(ledger.events) == 1


async def test_what_is_not_capacity_records_nothing() -> None:
    service, ledger, _ = _service()
    assert (await _fail(service, AuthenticationFailed())).result == "not_capacity"
    assert ledger.events == []


async def test_an_unknown_target_engine_is_refused() -> None:
    service, _, _ = _service(target_engine="no-such-loop")
    with pytest.raises(ValueError, match="no-such-loop"):
        await _fail(service)


async def test_a_parked_gate_records_nothing() -> None:
    service, ledger, _ = _service(GateMode.HUMAN)
    decision = await _fail(service)
    assert decision.result == "parked" and decision.gate is not None
    assert decision.gate.mode is GateMode.HUMAN and ledger.events == []


async def test_handback_only_after_a_recorded_ok_probe() -> None:
    service, ledger, clock = _service()
    with pytest.raises(HandbackRefused, match="no successful probe"):
        await _back(service)
    await _fail(service)
    clock.at = T0 + timedelta(hours=1)
    status = await service.record_probe(PROJECT, engine=EngineId.CLAUDELOOP, ok=False, detail="429")
    assert status.active and not status.may_hand_back
    with pytest.raises(HandbackRefused):
        await _back(service)
    status = await service.record_probe(PROJECT, engine=EngineId.CLAUDELOOP, ok=True)
    assert status.may_hand_back
    decision = await _back(service)
    assert decision.result == "handed_back" and decision.next_engine is EngineId.CLAUDELOOP
    assert ledger.events[-1].kind is EventKind.ENGINE_HANDED_BACK
    assert ledger.events[-1].payload["probe_at"] == clock.at.isoformat()
    assert not (await service.status(PROJECT)).active


async def test_a_handback_whose_gate_parks_records_nothing() -> None:
    service, ledger, _ = _service()
    ledger.add(EventKind.ENGINE_FAILED_OVER, {"from_engine": "claudeloop"}, T0)
    ledger.add(EventKind.ENGINE_PROBED, {"ok": True, "engine": "claudeloop"}, T0)
    parked = EngineFailoverService(
        settings=FailoverSettings(),
        ledger=ledger,
        store=Store(ledger),
        clock=Clock(),
        gate=_gate(GateMode.HUMAN),
    )
    assert (await _back(parked)).result == "parked"
    assert len(ledger.events) == 2
    assert (await _back(service)).result == "handed_back"


async def test_a_failover_naming_no_known_engine_cannot_hand_back() -> None:
    service, ledger, _ = _service()
    ledger.add(EventKind.ENGINE_FAILED_OVER, {"from_engine": "martian"}, T0)
    ledger.add(EventKind.ENGINE_PROBED, {"ok": True, "engine": "martian"}, T0)
    with pytest.raises(HandbackRefused, match="no known engine"):
        await _back(service)


async def test_untrusted_and_unrelated_events_are_ignored() -> None:
    service, ledger, _ = _service()
    ledger.add(EventKind.ENGINE_FAILED_OVER, {"from_engine": "claudeloop"}, T0, trusted=False)
    ledger.add(EventKind.GATE_ANSWERED, {}, T0)
    assert not (await service.status(PROJECT)).active


async def test_a_probe_of_another_engine_does_not_authorise_handback() -> None:
    service, _, _ = _service()
    await _fail(service)
    status = await service.record_probe(PROJECT, engine=EngineId.GPTOSSLOOP, ok=True)
    assert not status.may_hand_back
    with pytest.raises(HandbackRefused):
        await _back(service)
