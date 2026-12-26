# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A paid selection that passed over a sovereign adapter is declared on the ledger (vibey#591,
sub-doctrine 8.a)."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.test_engine_dispatch import FakeDispatchStore, _Dispatch, _hybrid_policy
from tests.application.test_engine_selection import NOW, FixedClock, _Guard
from tests.application.test_engine_selector import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    _healthy_record,
)
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.failover_restriction import FailoverRestriction
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.loop_selector import LoopSelector
from vibey.application.engine.services.selecting_engine_provider import SelectingEngineProvider
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

DESCRIPTORS = ClaudeloopLocalDescriptors.by_engine_id()
SOVEREIGN = EngineId.GPTOSSLOOP
BOTH = (SOVEREIGN, EngineId.CLAUDELOOP)


class Worker:
    """The production provider over in-memory stores, and what a test reads back."""

    def __init__(
        self,
        tmp_path: Path,
        pool: tuple[EngineId, ...],
        *,
        declaring: bool = True,
        dispatch: _Dispatch | None = None,
        failover: _Guard | None = None,
    ) -> None:
        self.project_id: UUID = uuid4()
        self.health = FakeEngineHealthRepository()
        self.ledger = InMemoryLedgerRepository(projects=(self.project_id,))
        self.job = replace(
            make_job(self.project_id, attempts=1),
            project_id=self.project_id,
            state=JobState.LEASED,
            lease_owner="w1",
        )
        self.jobs = FakeJobRepository([self.job])
        service = EngineHealthService(self.health)
        self.provider = SelectingEngineProvider(
            selector=EngineSelector(
                health_service=service,
                cursor_repository=FakeRotationCursorRepository(),
                descriptors=DESCRIPTORS,
            ),
            health=service,
            adapters={
                engine: ScriptedEngine(
                    descriptor=DESCRIPTORS[engine], base_dir=tmp_path / engine.value
                )
                for engine in pool
            },
            jobs=self.jobs,
            clock=FixedClock(),
            owner="w1",
            # EngineSelected events go to their own ledger: these tests read declarations.
            ledger=PostgresReviewLedger(
                InMemoryLedgerRepository(projects=(self.project_id,)), phase=Phase.BUILD
            ),
            decisions=(PostgresReviewLedger(self.ledger, phase=Phase.BUILD) if declaring else None),
            loop_selector=LoopSelector(descriptors=DESCRIPTORS) if declaring else None,
            dispatch=dispatch,
            failover=failover,
        )

    async def row(self, engine: EngineId, **overrides: object) -> None:
        await self.health.upsert(_healthy_record(self.project_id, engine, **overrides))

    async def selected(self) -> EngineId:
        return (await self.provider.select_for(self.job)).descriptor.engine_id


async def test_a_paid_selection_declares_why_each_sovereign_adapter_lost(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH)
    await worker.row(SOVEREIGN, circuit="open", capacity_state="WindowExhausted")
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP

    (event,) = worker.ledger.events
    assert event.kind is EventKind.PAID_FALLBACK_DECLARED
    assert event.phase is Phase.BUILD
    assert event.job_id == worker.job.id
    assert event.payload == {
        "loop_id": "paidloop",
        "engine_id": "claudeloop",
        "invocation": "subprocess",
        "sovereign_adapters": [
            {
                "engine_id": "gptossloop",
                "reason": "circuit_open",
                "capacity_state": "WindowExhausted",
                "detail": "",
            }
        ],
        "rule": "sub-doctrine 8.a",
    }
    assert not _times_or_deadlines(event.payload)


def _times_or_deadlines(value: object) -> bool:
    if isinstance(value, Mapping):
        return bool({"resets_at", "credits", "capacity"} & set(value)) or any(
            _times_or_deadlines(item) for item in value.values()
        )
    if isinstance(value, list | tuple):
        return any(_times_or_deadlines(item) for item in value)
    return isinstance(value, datetime)


async def test_a_sovereign_selection_writes_nothing(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH)
    await worker.row(SOVEREIGN)
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is SOVEREIGN
    assert worker.ledger.events == ()


async def test_a_sovereign_adapter_with_no_health_row_is_named(tmp_path: Path) -> None:
    """Claudeloop-local is not preflighted here (it is not in `local_engines`), so it has no
    row and is named for that."""
    worker = Worker(tmp_path, BOTH)
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP

    (event,) = worker.ledger.events
    assert event.payload["sovereign_adapters"] == [
        {
            "engine_id": "gptossloop",
            "reason": "no_health_row",
            "capacity_state": None,
            "detail": "",
        }
    ]


async def test_a_paid_only_pool_passes_nothing_over_and_writes_nothing(tmp_path: Path) -> None:
    """The default install (ADR-0107): the paid engine is the declared default, not a
    fallback. Whether it is declared too is the operator's to decide (vibey#591)."""
    worker = Worker(tmp_path, (EngineId.CLAUDELOOP,))
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP
    assert worker.ledger.events == ()


async def test_the_declaration_follows_the_assignment(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH)
    await worker.row(EngineId.CLAUDELOOP)
    worker.ledger.fail_next_append(RuntimeError("ledger down"))

    with pytest.raises(RuntimeError, match="ledger down"):
        await worker.selected()

    stored = await worker.jobs.get(worker.job.id)
    assert stored is not None
    assert stored.assigned_engine == "claudeloop"


async def test_without_the_collaborators_nothing_is_declared(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH, declaring=False)
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP
    assert worker.ledger.events == ()


@pytest.mark.parametrize("given", ["decisions", "loop_selector"])
def test_half_a_declaration_is_refused(given: str) -> None:
    ledger = LedgerViews.review(InMemoryLedgerRepository())
    service = EngineHealthService(FakeEngineHealthRepository())
    selector = EngineSelector(
        health_service=service,
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=DESCRIPTORS,
    )
    with pytest.raises(ValueError, match="given together or not at all"):
        SelectingEngineProvider(
            selector=selector,
            health=service,
            adapters={},
            jobs=FakeJobRepository(),
            clock=FixedClock(),
            owner="w1",
            ledger=ledger,
            decisions=ledger if given == "decisions" else None,
            loop_selector=(
                LoopSelector(descriptors=DESCRIPTORS) if given == "loop_selector" else None
            ),
        )


async def test_no_eligible_engine_still_defers_on_the_declaring_path(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH)

    with pytest.raises(CapacityDeferred) as raised:
        await worker.selected()

    assert raised.value.retry_at == NOW + timedelta(minutes=5)
    assert worker.ledger.events == ()


async def test_a_hybrid_selection_is_declared_like_any_other(tmp_path: Path) -> None:
    worker = Worker(tmp_path, BOTH, dispatch=_Dispatch(_hybrid_policy(), FakeDispatchStore()))
    await worker.row(SOVEREIGN, circuit="open", capacity_state="CreditsExhausted")
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP

    (event,) = worker.ledger.events
    assert event.payload["sovereign_adapters"][0]["reason"] == "circuit_open"  # type: ignore[index]


async def test_a_failover_to_a_paid_target_still_names_the_sovereign_adapters(
    tmp_path: Path,
) -> None:
    """The failover confines the choice to its target; the declaration still reads the
    whole pool."""
    failover = _Guard(FailoverRestriction(EngineId.CLAUDELOOP, Effort.ULTRA))
    worker = Worker(tmp_path, BOTH, failover=failover)
    await worker.row(SOVEREIGN, installed=False)
    await worker.row(EngineId.CLAUDELOOP)

    assert await worker.selected() is EngineId.CLAUDELOOP

    (event,) = worker.ledger.events
    assert event.payload["sovereign_adapters"][0]["reason"] == "not_installed"  # type: ignore[index]
