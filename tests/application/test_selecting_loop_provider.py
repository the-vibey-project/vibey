# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The service-mode BUILD provider (vibey#596, ADR-0046 §2-§3): the outer decision, the route
over the bus, and what it writes to the ledger -- over in-memory seams only."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.test_engine_selection import NOW, FixedClock, _WallClock
from tests.application.test_engine_selector import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    _healthy_record,
)
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.engine_probe_outcome import EngineProbeOutcome
from vibey.application.engine.contracts.failover_restriction import FailoverRestriction
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.engine_provider_interface import (
    EngineProviderInterface,
)
from vibey.application.engine.services.loop_selector import LoopSelector
from vibey.application.engine.services.selecting_loop_provider import SelectingLoopProvider
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.dispatch_load import DispatchLoad
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.slot_hold import SlotHold
from vibey.domain.engine.services.engine_dispatch_policy import EngineDispatchPolicy
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.in_memory_loop_routing import InMemoryLoopRouting
from vibey.infrastructure.engine.services.in_memory_routed_adapter_binder import (
    InMemoryRoutedAdapterBinder,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics

DESCRIPTORS = ClaudeloopLocalDescriptors.by_engine_id()
SOVEREIGN = EngineId.GPTOSSLOOP
BOTH = (SOVEREIGN, EngineId.CLAUDELOOP)
ROUTE_ID = UUID("11111111-1111-4111-8111-111111111111")


def reply(
    loop: Loop,
    status: RouteStatus = RouteStatus.ROUTED,
    *,
    engine: str | None = None,
    reason: str = "resident",
) -> RunRouted:
    routed = status is RouteStatus.ROUTED
    return RunRouted(
        route_id=uuid4(),
        loop_id=loop,
        status=status,
        engine_id=engine if routed else None,
        seat=engine if routed else None,
        model="gpt-oss:20b" if routed else None,
        switched=False,
        reason=reason,
        routed_at=NOW,
        route_ms=2.5,
        seat_depth=0,
        seat_oldest_wait_seconds=None,
    )


SOVEREIGN_ROUTED = reply(Loop.SOVEREIGNLOOP, engine="gptossloop")
PAID_ROUTED = reply(Loop.PAIDLOOP, engine="claudeloop")


class Worker:
    """The provider over in-memory stores, and what a test reads back."""

    def __init__(
        self,
        tmp_path: Path,
        replies: dict[Loop, RunRouted | None],
        *,
        pool: tuple[EngineId, ...] = BOTH,
        allow_list: frozenset[EngineId] | None = None,
        local_engines: tuple[EngineId, ...] = (),
        metrics: TelemetryMetrics | None = None,
        attempts: int = 1,
        assigned: str | None = None,
        stored: dict[str, object] | None = None,
        clock: FixedClock | _WallClock | None = None,
        **features: object,
    ) -> None:
        self.project_id = uuid4()
        # `stored` is a claudeloop row read as stored, for values no writer would accept.
        self.health_rows = FakeEngineHealthRepository(
            []
            if stored is None
            else [_healthy_record(self.project_id, EngineId.CLAUDELOOP, **stored)]
        )
        self.ledger = InMemoryLedgerRepository(projects=(self.project_id,))
        self.job = replace(
            make_job(self.project_id, attempts=attempts),
            project_id=self.project_id,
            state=JobState.LEASED,
            lease_owner="w1",
            assigned_engine=assigned,
        )
        self.jobs = FakeJobRepository([self.job])
        self.health = EngineHealthService(self.health_rows)
        self.adapters = {
            engine: ScriptedEngine(descriptor=DESCRIPTORS[engine], base_dir=tmp_path / engine.value)
            for engine in pool
        }
        self.routing = InMemoryLoopRouting(replies)
        self.binder = InMemoryRoutedAdapterBinder(
            {engine.value: adapter for engine, adapter in self.adapters.items()}
        )
        self.provider = SelectingLoopProvider(
            selector=EngineSelector(
                health_service=self.health,
                cursor_repository=FakeRotationCursorRepository(),
                descriptors=DESCRIPTORS,
            ),
            loop_selector=LoopSelector(descriptors=DESCRIPTORS),
            routing=self.routing,
            binder=self.binder,
            health=self.health,
            adapters=self.adapters,
            jobs=self.jobs,
            decisions=PostgresReviewLedger(self.ledger, phase=Phase.BUILD),
            clock=clock or FixedClock(),
            owner="w1",
            allow_list=allow_list,
            local_engines=local_engines,
            metrics=metrics,
            route_ids=lambda: ROUTE_ID,
            **features,  # type: ignore[arg-type]
        )

    async def row(self, engine: EngineId, **overrides: object) -> None:
        await self.health_rows.upsert(_healthy_record(self.project_id, engine, **overrides))

    async def assigned_engine(self) -> str | None:
        stored = await self.jobs.get(self.job.id)
        assert stored is not None
        return stored.assigned_engine

    def kinds(self) -> list[EventKind]:
        """The routing events, apart from the `EngineSelected` each decision also writes."""
        return [e.kind for e in self.ledger.events if e.kind is not EventKind.ENGINE_SELECTED]

    def payloads(self, kind: EventKind) -> list[Mapping[str, object]]:
        return [e.payload for e in self.ledger.events if e.kind is kind]


async def healthy(tmp_path: Path, replies: dict[Loop, RunRouted | None]) -> Worker:
    worker = Worker(tmp_path, replies)
    await worker.row(SOVEREIGN)
    await worker.row(EngineId.CLAUDELOOP)
    return worker


async def sovereign_only(tmp_path: Path, replies: dict[Loop, RunRouted | None]) -> Worker:
    worker = Worker(tmp_path, replies)
    await worker.row(SOVEREIGN)
    return worker


async def test_a_healthy_sovereign_pool_routes_to_sovereignloop_and_records_the_route(
    tmp_path: Path,
) -> None:
    worker = await sovereign_only(tmp_path, {Loop.SOVEREIGNLOOP: SOVEREIGN_ROUTED})

    adapter = await worker.provider.select_for(worker.job)

    assert adapter is worker.adapters[SOVEREIGN]
    assert worker.routing.requests == [
        RouteRequest(
            route_id=ROUTE_ID,
            loop_id=Loop.SOVEREIGNLOOP,
            project_id=worker.project_id,
            candidates=(RouteCandidate("gptossloop", 1),),
            pin=None,
            model_pin=None,
            min_context=None,
            requested_at=NOW,
            caller="w1",
        )
    ]
    assert worker.routing.waits == [timedelta(seconds=30)]
    assert await worker.assigned_engine() == "gptossloop"
    record = await worker.health.get_or_create(worker.project_id, SOVEREIGN)
    assert record.selected_count == 1
    selected, event = worker.ledger.events
    assert selected.kind is EventKind.ENGINE_SELECTED
    assert (selected.payload["outcome"], selected.payload["winner"]) == ("selected", "gptossloop")
    assert event.kind is EventKind.LOOP_ROUTED
    assert event.phase is Phase.BUILD
    assert event.job_id == worker.job.id
    assert event.payload == {
        "route_id": str(ROUTE_ID),
        "loop_id": "sovereignloop",
        "engine_id": "gptossloop",
        "seat": "gptossloop",
        "model": "gpt-oss:20b",
        "switched": False,
        "reason": "resident",
        "route_ms": 2.5,
        "seat_depth": 0,
        "seat_oldest_wait_seconds": None,
    }


async def test_an_unroutable_paid_loop_falls_to_the_sovereign_adapter(tmp_path: Path) -> None:
    worker = await healthy(
        tmp_path,
        {
            Loop.PAIDLOOP: reply(Loop.PAIDLOOP, RouteStatus.UNROUTABLE, reason="no seat"),
            Loop.SOVEREIGNLOOP: SOVEREIGN_ROUTED,
        },
    )

    adapter = await worker.provider.select_for(worker.job)

    assert adapter is worker.adapters[SOVEREIGN]
    assert [request.loop_id for request in worker.routing.requests] == [
        Loop.PAIDLOOP,
        Loop.SOVEREIGNLOOP,
    ]
    assert worker.kinds() == [EventKind.LOOP_ROUTED]


async def test_an_unhealthy_sovereign_pool_goes_straight_to_paidloop(tmp_path: Path) -> None:
    worker = Worker(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED})
    await worker.row(SOVEREIGN, circuit="open", capacity_state="WindowExhausted")
    await worker.row(EngineId.CLAUDELOOP)

    await worker.provider.select_for(worker.job)

    assert [request.loop_id for request in worker.routing.requests] == [Loop.PAIDLOOP]
    declared = worker.payloads(EventKind.PAID_FALLBACK_DECLARED)[0]["sovereign_adapters"]
    assert declared[0]["reason"] == "circuit_open"  # type: ignore[index]
    assert declared[0]["capacity_state"] == "WindowExhausted"  # type: ignore[index]


async def test_a_paid_only_pool_is_routed_but_passes_nothing_over(tmp_path: Path) -> None:
    worker = Worker(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, pool=(EngineId.CLAUDELOOP,))
    await worker.row(EngineId.CLAUDELOOP)

    await worker.provider.select_for(worker.job)

    assert worker.kinds() == [EventKind.LOOP_ROUTED]


async def test_no_router_answer_is_saturation_never_a_fallback(tmp_path: Path) -> None:
    worker = await healthy(tmp_path, {})

    with pytest.raises(EngineQueueSaturated) as raised:
        await worker.provider.select_for(worker.job)

    assert raised.value.retry_at == NOW + timedelta(seconds=30)
    assert raised.value.detail == "no paidloop router answered within 30s"
    assert len(worker.routing.requests) == 1
    assert worker.ledger.events == ()
    assert await worker.assigned_engine() is None


async def test_a_dead_lettered_route_is_saturation(tmp_path: Path) -> None:
    worker = await healthy(
        tmp_path,
        {
            Loop.PAIDLOOP: reply(
                Loop.PAIDLOOP,
                RouteStatus.DEAD_LETTERED,
                reason="route request dead-lettered after 3 deliveries",
            )
        },
    )

    with pytest.raises(EngineQueueSaturated) as raised:
        await worker.provider.select_for(worker.job)

    assert raised.value.detail == (
        "the paidloop router dead-lettered the route: "
        "route request dead-lettered after 3 deliveries"
    )
    assert len(worker.routing.requests) == 1


async def test_both_loops_unroutable_defers_with_every_reason(tmp_path: Path) -> None:
    worker = await healthy(
        tmp_path,
        {
            Loop.SOVEREIGNLOOP: reply(Loop.SOVEREIGNLOOP, RouteStatus.UNROUTABLE, reason="a"),
            Loop.PAIDLOOP: reply(Loop.PAIDLOOP, RouteStatus.UNROUTABLE, reason="b"),
        },
    )

    with pytest.raises(CapacityDeferred) as raised:
        await worker.provider.select_for(worker.job)

    assert raised.value.retry_at == NOW + timedelta(minutes=5)
    assert str(raised.value).endswith(
        "no loop can take this job: paidloop: unroutable (b); sovereignloop: unroutable (a)"
    )


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        (None, "claudeloop: no_health_row"),
        ({"circuit": "tripped"}, "claudeloop: circuit_open (unrecognized circuit state tripped)"),
        ({"ewma_failure": 1.0}, "no adapter in the pool has positive weight"),
    ],
)
async def test_nothing_that_could_take_the_job_defers_without_routing(
    tmp_path: Path, stored: dict[str, object] | None, expected: str
) -> None:
    worker = Worker(tmp_path, {}, pool=(EngineId.CLAUDELOOP,), stored=stored)

    with pytest.raises(CapacityDeferred) as raised:
        await worker.provider.select_for(worker.job)

    assert str(raised.value).endswith(f"no loop can take this job: {expected}")
    assert worker.routing.requests == []


async def test_a_routed_engine_outside_the_pool_defers(tmp_path: Path) -> None:
    worker = Worker(
        tmp_path,
        {Loop.PAIDLOOP: reply(Loop.PAIDLOOP, engine="codexloop")},
        pool=(EngineId.CLAUDELOOP,),
    )
    await worker.row(EngineId.CLAUDELOOP)

    with pytest.raises(CapacityDeferred) as raised:
        await worker.provider.select_for(worker.job)

    assert str(raised.value).endswith("routed engine codexloop has no configured adapter")
    assert [p["outcome"] for p in worker.payloads(EventKind.ENGINE_SELECTED)] == ["no_adapter"]


async def test_local_engines_are_preflighted_before_selection(tmp_path: Path) -> None:
    worker = Worker(tmp_path, {Loop.SOVEREIGNLOOP: SOVEREIGN_ROUTED}, local_engines=(SOVEREIGN,))

    await worker.provider.select_for(worker.job)

    assert [request.loop_id for request in worker.routing.requests] == [Loop.SOVEREIGNLOOP]


async def test_a_warm_sovereign_session_never_beats_a_healthy_paid_adapter(
    tmp_path: Path,
) -> None:
    worker = Worker(
        tmp_path,
        {Loop.PAIDLOOP: PAID_ROUTED},
        attempts=2,
        assigned="gptossloop",
    )
    await worker.row(SOVEREIGN)
    await worker.row(EngineId.CLAUDELOOP)

    await worker.provider.select_for(worker.job)

    assert [request.loop_id for request in worker.routing.requests] == [Loop.PAIDLOOP]


async def test_metrics_record_the_routed_selection(tmp_path: Path) -> None:
    metrics = TelemetryMetrics()
    worker = Worker(tmp_path, {Loop.SOVEREIGNLOOP: SOVEREIGN_ROUTED}, metrics=metrics)
    await worker.row(SOVEREIGN)

    await worker.provider.select_for(worker.job)

    assert metrics.export_metrics(worker.project_id)["engine_selections"] == {"gptossloop": 1}


def test_the_pool_is_the_adapters_narrowed_by_the_allow_list(tmp_path: Path) -> None:
    worker = Worker(tmp_path, {}, allow_list=frozenset({SOVEREIGN}))

    assert worker.provider.pool == {SOVEREIGN}
    assert isinstance(worker.provider, EngineProviderInterface)


class Failover:
    """A failover that requires `target`, or none; counts the prober's looks."""

    def __init__(self, target: EngineId | None) -> None:
        self.target = target
        self.ticked: list[UUID] = []

    async def restriction(self, project_id: UUID) -> FailoverRestriction | None:
        return None if self.target is None else FailoverRestriction(self.target, Effort.LOW)

    async def tick(self, project_id: UUID) -> EngineProbeOutcome:
        self.ticked.append(project_id)
        return EngineProbeOutcome("idle")


class Dispatch:
    """The hybrid dispatch service over a fixed policy and load."""

    def __init__(
        self,
        *,
        mode: DispatchMode = DispatchMode.HYBRID,
        in_flight: Mapping[EngineId, int] | None = None,
        waited: float = 10_000.0,
        reserves: bool = True,
    ) -> None:
        self.declared = EngineDispatchPolicy(
            mode=mode,
            overflow_after_seconds=60,
            paid_daily_cap=1,
            slot_poll_seconds=15,
        )
        self.measured = DispatchLoad(
            in_flight=dict(in_flight or {}), waited_seconds=waited, paid_overflow_today=0
        )
        self.reserves = reserves
        self.held: list[SlotHold] = []
        self.reserved: list[EngineId] = []

    async def policy(self, project_id: UUID) -> EngineDispatchPolicy:
        return self.declared

    async def load(self, job: JobRecord) -> DispatchLoad:
        return self.measured

    async def hold(self, job: JobRecord, hold: SlotHold, policy: object) -> datetime:
        self.held.append(hold)
        return NOW + timedelta(seconds=hold.retry_after_seconds)

    async def reserve_overflow(
        self, job: JobRecord, engine_id: EngineId, grounds: object, policy: object
    ) -> bool:
        self.reserved.append(engine_id)
        return self.reserves


FULL_LOCAL = {SOVEREIGN: 99}


async def featured(
    tmp_path: Path, replies: dict[Loop, RunRouted | None], **features: object
) -> Worker:
    worker = Worker(tmp_path, replies, **features)  # type: ignore[arg-type]
    await worker.row(SOVEREIGN)
    await worker.row(EngineId.CLAUDELOOP)
    return worker


async def test_an_active_failover_routes_only_its_target_and_ticks_the_prober(
    tmp_path: Path,
) -> None:
    failover = Failover(EngineId.CLAUDELOOP)
    worker = await featured(
        tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, failover=failover, failover_prober=failover
    )

    adapter = await worker.provider.select_for(worker.job)

    assert adapter is worker.adapters[EngineId.CLAUDELOOP]
    assert failover.ticked == [worker.project_id]
    assert [r.loop_id for r in worker.routing.requests] == [Loop.PAIDLOOP]
    assert worker.routing.requests[0].candidates == (RouteCandidate("claudeloop", 3),)
    # The sovereign engine was healthy: confinement is the reason, not a fallback to declare.
    assert worker.kinds() == [EventKind.LOOP_ROUTED]


async def test_a_confined_paid_choice_declares_what_the_whole_pool_passed_over(
    tmp_path: Path,
) -> None:
    worker = Worker(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, failover=Failover(EngineId.CLAUDELOOP))
    await worker.row(SOVEREIGN, circuit="open", capacity_state="WindowExhausted")
    await worker.row(EngineId.CLAUDELOOP)

    await worker.provider.select_for(worker.job)

    declared = worker.payloads(EventKind.PAID_FALLBACK_DECLARED)[0]["sovereign_adapters"]
    assert declared[0]["reason"] == "circuit_open"  # type: ignore[index]


async def test_a_failover_target_that_cannot_take_the_job_falls_back_to_rotation(
    tmp_path: Path,
) -> None:
    worker = await featured(
        tmp_path,
        {
            Loop.PAIDLOOP: reply(Loop.PAIDLOOP, RouteStatus.UNROUTABLE, reason="no seat"),
            Loop.SOVEREIGNLOOP: SOVEREIGN_ROUTED,
        },
        failover=Failover(EngineId.CLAUDELOOP),
    )

    adapter = await worker.provider.select_for(worker.job)

    assert adapter is worker.adapters[SOVEREIGN]
    assert [r.loop_id for r in worker.routing.requests] == [
        Loop.PAIDLOOP,
        Loop.PAIDLOOP,
        Loop.SOVEREIGNLOOP,
    ]


@pytest.mark.parametrize("target", [None, EngineId.CODEXLOOP])
async def test_no_restriction_on_this_pool_is_normal_rotation(
    tmp_path: Path, target: EngineId | None
) -> None:
    worker = await featured(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, failover=Failover(target))

    assert await worker.provider.select_for(worker.job) is worker.adapters[EngineId.CLAUDELOOP]


async def test_hybrid_dispatch_sends_a_waited_job_to_paid_overflow(tmp_path: Path) -> None:
    dispatch = Dispatch(in_flight=FULL_LOCAL)
    worker = await featured(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, dispatch=dispatch)

    adapter = await worker.provider.select_for(worker.job)

    assert adapter is worker.adapters[EngineId.CLAUDELOOP]
    assert worker.routing.requests[0].candidates == (RouteCandidate("claudeloop", 3),)
    assert dispatch.reserved == [EngineId.CLAUDELOOP]


async def test_overflow_lost_to_another_worker_starts_nothing(tmp_path: Path) -> None:
    dispatch = Dispatch(in_flight=FULL_LOCAL, reserves=False)
    worker = await featured(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, dispatch=dispatch)

    with pytest.raises(CapacityDeferred, match="paid overflow cap of 1 was reached"):
        await worker.provider.select_for(worker.job)

    assert await worker.assigned_engine() is None
    assert worker.ledger.events == ()


async def test_hybrid_dispatch_holds_a_job_for_a_local_slot(tmp_path: Path) -> None:
    dispatch = Dispatch(in_flight=FULL_LOCAL, waited=0.0)
    worker = await featured(tmp_path, {}, dispatch=dispatch)

    with pytest.raises(CapacityDeferred) as raised:
        await worker.provider.select_for(worker.job)

    assert raised.value.retry_at == NOW + timedelta(seconds=15)
    assert len(dispatch.held) == 1
    assert worker.routing.requests == []
    assert worker.ledger.events == ()


async def test_hybrid_dispatch_never_plans_an_unroutable_loop_again(tmp_path: Path) -> None:
    worker = await featured(
        tmp_path,
        {
            Loop.SOVEREIGNLOOP: reply(Loop.SOVEREIGNLOOP, RouteStatus.UNROUTABLE, reason="a"),
            Loop.PAIDLOOP: PAID_ROUTED,
        },
        dispatch=Dispatch(),
    )

    assert await worker.provider.select_for(worker.job) is worker.adapters[EngineId.CLAUDELOOP]
    assert [r.loop_id for r in worker.routing.requests] == [Loop.SOVEREIGNLOOP, Loop.PAIDLOOP]


async def test_singleton_dispatch_is_the_undispatched_selection(tmp_path: Path) -> None:
    dispatch = Dispatch(mode=DispatchMode.SINGLETON, in_flight=FULL_LOCAL)
    worker = await featured(tmp_path, {Loop.PAIDLOOP: PAID_ROUTED}, dispatch=dispatch)

    assert await worker.provider.select_for(worker.job) is worker.adapters[EngineId.CLAUDELOOP]
    assert dispatch.reserved == []


async def test_nothing_eligible_is_ledgered_as_a_selection_of_nothing(tmp_path: Path) -> None:
    worker = Worker(tmp_path, {}, pool=(EngineId.CLAUDELOOP,))

    with pytest.raises(CapacityDeferred):
        await worker.provider.select_for(worker.job)

    (payload,) = worker.payloads(EventKind.ENGINE_SELECTED)
    assert (payload["outcome"], payload["winner"]) == ("no_eligible_engine", None)


async def test_an_ageing_paid_login_is_rechecked_before_selection(tmp_path: Path) -> None:
    worker = Worker(
        tmp_path,
        {Loop.PAIDLOOP: PAID_ROUTED},
        pool=(EngineId.CLAUDELOOP,),
        clock=_WallClock(),
    )
    stale = datetime.now(UTC) - EngineSelector.AUTH_TTL * 2
    await worker.row(EngineId.CLAUDELOOP, auth_ok_at=stale)

    await worker.provider.select_for(worker.job)

    record = await worker.health.get_or_create(worker.project_id, EngineId.CLAUDELOOP)
    assert record.auth_ok_at is not None and record.auth_ok_at > stale


@pytest.mark.parametrize("standby", [frozenset(), frozenset({SOVEREIGN})])
async def test_a_pool_that_waiting_cannot_fix_asks_a_person(
    tmp_path: Path, standby: frozenset[EngineId]
) -> None:
    """ADR-0143: an engine that is not installed will not install itself, so nothing is
    deferred. A switched-on engine nobody chose is named in the reason."""
    pool = (SOVEREIGN, EngineId.CLAUDELOOP) if standby else (EngineId.CLAUDELOOP,)
    worker = Worker(tmp_path, {}, pool=pool, standby=standby)
    await worker.row(EngineId.CLAUDELOOP, installed=False)

    with pytest.raises(NoUsableEngine) as raised:
        await worker.provider.select_for(worker.job)

    assert ("gptossloop is switched on but not chosen" in str(raised.value)) is bool(standby)
    assert worker.routing.requests == []
