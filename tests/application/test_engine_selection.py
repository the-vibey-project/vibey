# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Per-job selection inputs, the selecting provider, and outcome recording."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, handle_leased, make_job
from tests.application.test_engine_selector import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    _healthy_record,
)
from tests.fakes.build import InMemoryWorktrees, RecordingProvisioner, ScriptedGateRunner
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.engine_failover_reaction import EngineFailoverReaction
from vibey.application.engine.contracts.engine_probe_outcome import EngineProbeOutcome
from vibey.application.engine.contracts.failover_restriction import FailoverRestriction
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.spend_metering_ledger_interface import (
    SpendMeteringLedgerInterface,
)
from vibey.application.engine.services.rotation_recording_handler import RotationRecordingHandler
from vibey.application.engine.services.selecting_engine_provider import SelectingEngineProvider
from vibey.application.engine.services.spend_metering_ledger import SpendMeteringLedger
from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.phase_spend import PhaseSpend
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics

NOW = datetime(2026, 8, 19, tzinfo=UTC)


class FixedClock:
    def now(self) -> datetime:
        return NOW


def _implement_job(**overrides: object) -> JobRecord:
    return replace(make_job(uuid4(), attempts=1), **overrides)  # type: ignore[arg-type]


# ── selection_inputs_for_job ─────────────────────────────────────────────────


def test_first_attempt_has_no_affinity_and_no_exclusion() -> None:
    inputs = EngineSelection.selection_inputs_for_job(_implement_job(attempts=1))

    assert inputs.requirement.effort is Effort.LOW
    assert inputs.requirement.excluded == frozenset()
    assert inputs.affinity is None


def test_same_tier_retry_sticks_to_the_previous_engine() -> None:
    job = _implement_job(attempts=2, assigned_engine="claudeloop")

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.LOW
    assert inputs.affinity is EngineId.CLAUDELOOP
    assert inputs.requirement.excluded == frozenset()


def test_tier_crossing_forces_rotation_away_from_the_previous_engine() -> None:
    job = _implement_job(attempts=3, assigned_engine="claudeloop")

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.STANDARD
    assert inputs.requirement.excluded == frozenset({EngineId.CLAUDELOOP})
    assert inputs.affinity is None


def test_attempt_four_is_a_same_tier_retry_again() -> None:
    job = _implement_job(attempts=4, assigned_engine="codexloop")

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.STANDARD
    assert inputs.affinity is EngineId.CODEXLOOP


def test_attempt_five_crosses_to_high_and_rotates() -> None:
    job = _implement_job(attempts=5, assigned_engine="codexloop")

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.HIGH
    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
@pytest.mark.parametrize("attempts", [4, 5])
def test_a_job_last_run_on_a_retired_engine_selects_freely(retired: str, attempts: int) -> None:
    """A job assigned before ADR-0078 retired its engine names an engine this vibey cannot
    run: it gets no affinity and excludes nothing, so it moves to an engine that exists."""
    inputs = EngineSelection.selection_inputs_for_job(
        _implement_job(attempts=attempts, assigned_engine=retired)
    )

    assert inputs.affinity is None
    assert inputs.requirement.excluded == frozenset()


def test_exhausted_ladder_selects_as_high_without_raising() -> None:
    """Attempt 7 is the handler's Park; selection must not preempt it."""
    job = _implement_job(attempts=7, assigned_engine="claudeloop")

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.HIGH


def test_retry_without_a_recorded_previous_engine_has_no_constraints() -> None:
    inputs = EngineSelection.selection_inputs_for_job(
        _implement_job(attempts=3, assigned_engine=None)
    )

    assert inputs.requirement.excluded == frozenset()
    assert inputs.affinity is None


def test_verify_excludes_the_implementer_at_low_effort() -> None:
    job = replace(
        make_job(uuid4(), attempts=1),
        kind="build.verify",
        requirement={"implementer_engine_id": "codexloop"},
    )

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.effort is Effort.LOW
    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})
    assert inputs.affinity is None


def test_verify_without_an_implementer_excludes_nothing() -> None:
    job = replace(make_job(uuid4(), attempts=1), kind="build.verify", requirement={})

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.excluded == frozenset()


# ── the one-engine pool's verify-independence waiver ─────────────────────────


def _verify_job(implementer: str, **overrides: object) -> JobRecord:
    requirement: dict[str, object] = {"implementer_engine_id": implementer}
    requirement.update(overrides)
    return replace(make_job(uuid4(), attempts=1), kind="build.verify", requirement=requirement)


def test_an_unknown_pool_keeps_verify_independence_absolute() -> None:
    """The default: a caller that cannot say what engines exist gets the
    strict rule, exclusion and all."""
    inputs = EngineSelection.selection_inputs_for_job(_verify_job("codexloop"))

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})
    assert inputs.independence_waived is False


def test_a_pool_with_a_second_engine_still_excludes_the_implementer() -> None:
    inputs = EngineSelection.selection_inputs_for_job(
        _verify_job("codexloop"),
        pool=frozenset({EngineId.CODEXLOOP, EngineId.CLAUDELOOP}),
    )

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})
    assert inputs.independence_waived is False


def test_a_one_engine_pool_lets_the_implementer_verify_its_own_work() -> None:
    """The wave-0 blocker: with `--engines qwenloop` the exclusion emptied
    the eligible set, NoEligibleEngine became a CapacityDeferred, and BUILD
    retried forever with no park and nothing in the ledger."""
    inputs = EngineSelection.selection_inputs_for_job(
        _verify_job("qwenloop"), pool=frozenset({EngineId.QWENLOOP})
    )

    assert inputs.requirement.excluded == frozenset()
    assert inputs.requirement.effort is Effort.LOW
    assert inputs.independence_waived is True


def test_a_durable_exclusion_that_empties_the_pool_waives_independence_too() -> None:
    """The rule is "would this exclusion leave nobody", not "is the pool
    exactly one engine": a wind-down exclusion can take the last reviewer
    just as effectively as a small pool."""
    inputs = EngineSelection.selection_inputs_for_job(
        _verify_job("claudeloop", excluded_engine_ids=["codexloop"]),
        pool=frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP}),
    )

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})
    assert inputs.independence_waived is True


def test_a_pool_that_does_not_contain_the_implementer_keeps_the_exclusion() -> None:
    """A stale implementer id (the engine has since been removed from the
    pool) leaves real reviewers available, so nothing is waived."""
    inputs = EngineSelection.selection_inputs_for_job(
        _verify_job("codexloop"), pool=frozenset({EngineId.CLAUDELOOP})
    )

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})
    assert inputs.independence_waived is False


def test_implement_jobs_never_waive_verify_independence() -> None:
    inputs = EngineSelection.selection_inputs_for_job(
        _implement_job(attempts=3, assigned_engine="claudeloop"),
        pool=frozenset({EngineId.CLAUDELOOP}),
    )

    assert inputs.independence_waived is False


# ── a tier-crossing retry rotates only when there is somewhere to rotate to ──


def test_a_one_engine_pool_cannot_rotate_so_the_escalated_retry_stays_on_it() -> None:
    """Excluding the only engine emptied the eligible set, and the job was deferred every
    five minutes for ever (a one-engine local pool, third attempt, effort low -> standard)."""
    inputs = EngineSelection.selection_inputs_for_job(
        _implement_job(attempts=3, assigned_engine="gptossloop"),
        pool=frozenset({EngineId.GPTOSSLOOP}),
    )

    assert inputs.requirement.effort is Effort.STANDARD  # the escalation still happens
    assert inputs.requirement.excluded == frozenset()
    assert inputs.affinity is EngineId.GPTOSSLOOP


def test_a_pool_with_another_engine_still_rotates_the_escalated_retry() -> None:
    inputs = EngineSelection.selection_inputs_for_job(
        _implement_job(attempts=3, assigned_engine="claudeloop"),
        pool=frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP}),
    )

    assert inputs.requirement.excluded == frozenset({EngineId.CLAUDELOOP})
    assert inputs.affinity is None


def test_a_durable_exclusion_that_leaves_nobody_to_rotate_to_waives_the_rotation() -> None:
    job = _implement_job(
        attempts=3,
        assigned_engine="claudeloop",
        requirement={"excluded_engine_ids": ["codexloop"]},
    )
    inputs = EngineSelection.selection_inputs_for_job(
        job, pool=frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP})
    )

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP})  # the durable one stays
    assert inputs.affinity is EngineId.CLAUDELOOP


# ── SelectingEngineProvider ──────────────────────────────────────────────────


class _Adapter:
    def __init__(self, engine_id: EngineId) -> None:
        self.descriptor = ClaudeloopLocalDescriptors.by_engine_id()[engine_id]


class _StandbyAdapter(_Adapter):
    async def preflight(self):  # type: ignore[no-untyped-def]
        from vibey.application.engine.contracts.preflight_result import PreflightResult

        return PreflightResult(installed=True, version="0.1.0", auth_ok=True)


def _ledger(repository: InMemoryLedgerRepository | None = None) -> PostgresReviewLedger:
    return PostgresReviewLedger(repository or InMemoryLedgerRepository(None), phase=Phase.BUILD)


async def _provider(
    engines: list[EngineId],
    *,
    repository: InMemoryLedgerRepository | None = None,
    adapters: dict[EngineId, _Adapter] | None = None,
    allow_list: frozenset[EngineId] | None = None,
    metrics: TelemetryMetrics | None = None,
) -> tuple[SelectingEngineProvider, EngineHealthService, FakeJobRepository, object]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    for engine_id in engines:
        await repo.upsert(_healthy_record(project_id, engine_id))
    health = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=health,
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    jobs = FakeJobRepository()
    provider = SelectingEngineProvider(
        selector=selector,
        health=health,
        adapters=adapters
        if adapters is not None
        else {engine_id: _Adapter(engine_id) for engine_id in engines},
        jobs=jobs,
        ledger=_ledger(repository),
        clock=FixedClock(),
        owner="w1",
        allow_list=allow_list,
        metrics=metrics,
    )
    return provider, health, jobs, project_id


async def test_select_for_records_selection_and_assigns_the_engine() -> None:
    provider, health, jobs, project_id = await _provider([EngineId.CLAUDELOOP])
    job = replace(make_job(project_id, attempts=1), project_id=project_id, lease_owner="w1")
    from vibey.domain.engine.models.job_state import JobState

    job = replace(job, state=JobState.LEASED)
    jobs._jobs[job.id] = job

    adapter = await provider.select_for(jobs._jobs[job.id])

    assert adapter.descriptor.engine_id is EngineId.CLAUDELOOP
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)
    assert record.selected_count == 1
    stored = jobs._jobs[job.id]
    assert stored.assigned_engine == "claudeloop"


async def test_select_for_records_telemetry_when_metrics_are_configured() -> None:
    metrics = TelemetryMetrics()
    provider, _, jobs, project_id = await _provider([EngineId.CLAUDELOOP], metrics=metrics)
    job = replace(make_job(project_id, attempts=1), project_id=project_id, lease_owner="w1")
    from vibey.domain.engine.models.job_state import JobState

    jobs._jobs[job.id] = replace(job, state=JobState.LEASED)

    await provider.select_for(jobs._jobs[job.id])

    assert metrics.export_metrics(project_id)["engine_selections"] == {"claudeloop": 1}


async def test_no_eligible_engine_becomes_capacity_deferred() -> None:
    provider, _, jobs, project_id = await _provider([])
    job = replace(make_job(project_id, attempts=1), project_id=project_id)

    with pytest.raises(CapacityDeferred) as excinfo:
        await provider.select_for(job)

    assert excinfo.value.retry_at == NOW + timedelta(minutes=5)


async def test_the_pool_is_the_adapters_narrowed_by_the_allow_list() -> None:
    provider, _, _, _ = await _provider(
        [EngineId.CLAUDELOOP, EngineId.CODEXLOOP],
        allow_list=frozenset({EngineId.CLAUDELOOP}),
    )

    assert provider.pool == frozenset({EngineId.CLAUDELOOP})


async def test_an_unrestricted_pool_is_every_configured_adapter() -> None:
    provider, _, _, _ = await _provider([EngineId.CLAUDELOOP, EngineId.CODEXLOOP])

    assert provider.pool == frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP})


async def test_a_one_engine_pool_selects_the_implementer_for_verify() -> None:
    """Regression: `--engines qwenloop` deferred every build.verify job
    forever, because the implementer exclusion left nothing eligible."""
    provider, _, _, project_id = await _provider(
        [EngineId.QWENLOOP], allow_list=frozenset({EngineId.QWENLOOP})
    )
    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "qwenloop"},
    )

    adapter = await provider.select_for(job)

    assert adapter.descriptor.engine_id is EngineId.QWENLOOP


async def test_a_two_engine_pool_still_rotates_the_verify_away() -> None:
    provider, _, _, project_id = await _provider([EngineId.CLAUDELOOP, EngineId.CODEXLOOP])
    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "codexloop"},
    )

    adapter = await provider.select_for(job)

    assert adapter.descriptor.engine_id is EngineId.CLAUDELOOP


class _SelectsAnEngineWithNoAdapter:
    """A selector that ignores the allow-list it is handed -- the defence below is for
    exactly the selector that misbehaves, so only a misbehaving one can reach it."""

    async def select_engine(self, project_id, requirement, **_: object):  # type: ignore[no-untyped-def]
        return EngineId.QWENLOOP, None


async def test_selected_engine_without_a_configured_adapter_defers() -> None:
    repo = FakeEngineHealthRepository()
    health = EngineHealthService(repo)
    provider = SelectingEngineProvider(
        selector=_SelectsAnEngineWithNoAdapter(),  # type: ignore[arg-type]
        health=health,
        adapters={EngineId.CLAUDELOOP: _Adapter(EngineId.CLAUDELOOP)},
        jobs=FakeJobRepository(),
        ledger=_ledger(),
        clock=FixedClock(),
        owner="w1",
    )
    project_id = uuid4()
    job = replace(make_job(project_id, attempts=1), project_id=project_id)

    with pytest.raises(CapacityDeferred) as excinfo:
        await provider.select_for(job)

    assert "no configured adapter" in excinfo.value.detail


async def test_selection_is_confined_to_the_pool_not_every_health_row() -> None:
    """A health row outlives the switch that wrote it. A local engine switched off
    since -- and now *preferred* by tier -- must not be offered to a worker with no
    adapter for it: that deferred the job forever instead of running a paid engine."""
    provider, _, _, project_id = await _provider(
        [EngineId.CLAUDELOOP, EngineId.QWENLOOP],
        adapters={EngineId.CLAUDELOOP: _Adapter(EngineId.CLAUDELOOP)},
    )
    job = replace(make_job(project_id, attempts=1), project_id=project_id)

    adapter = await provider.select_for(job)

    assert adapter.descriptor.engine_id is EngineId.CLAUDELOOP


class _LocalAdapter(_Adapter):
    """A local engine whose `doctor` passes (or not), counting how often it is asked."""

    def __init__(self, engine_id: EngineId, *, ready: bool = True) -> None:
        super().__init__(engine_id)
        self.ready = ready
        self.preflights = 0

    async def preflight(self):  # type: ignore[no-untyped-def]
        from vibey.application.engine.contracts.preflight_result import PreflightResult

        self.preflights += 1
        return PreflightResult(installed=True, version="0.1.0", auth_ok=self.ready)


def _local_provider(
    health: EngineHealthService,
    adapters: dict[EngineId, _Adapter],
    *,
    local_engines: tuple[EngineId, ...],
    allow_list: frozenset[EngineId] | None = None,
    standby: frozenset[EngineId] = frozenset(),
    clock: "FixedClock | _WallClock | None" = None,
) -> SelectingEngineProvider:
    return SelectingEngineProvider(
        selector=EngineSelector(
            health_service=health,
            cursor_repository=FakeRotationCursorRepository(),
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
        ),
        health=health,
        adapters=adapters,
        jobs=FakeJobRepository(),
        ledger=_ledger(),
        clock=clock or FixedClock(),
        owner="w1",
        allow_list=allow_list,
        local_engines=local_engines,
        standby=standby,
    )


async def test_an_enabled_local_engine_is_preflighted_and_backs_the_paid_one() -> None:
    """No cron records a local engine's health, so each selection refreshes it -- and
    the paid engine is still chosen first (ADR-0143)."""
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    local = _LocalAdapter(EngineId.QWENLOOP)
    provider = _local_provider(
        health,
        {EngineId.CLAUDELOOP: _Adapter(EngineId.CLAUDELOOP), EngineId.QWENLOOP: local},
        local_engines=(EngineId.QWENLOOP,),
    )

    selected = await provider.select_for(
        replace(make_job(project_id, attempts=1), project_id=project_id)
    )

    assert selected is not local
    assert local.preflights == 1
    record = await health.get_or_create(project_id, EngineId.QWENLOOP)
    assert record.installed and record.conformance_ok


async def test_a_local_engine_whose_doctor_fails_falls_back_to_paid() -> None:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    paid = _Adapter(EngineId.CLAUDELOOP)
    provider = _local_provider(
        health,
        {
            EngineId.CLAUDELOOP: paid,
            EngineId.QWENLOOP: _LocalAdapter(EngineId.QWENLOOP, ready=False),
        },
        local_engines=(EngineId.QWENLOOP,),
    )

    selected = await provider.select_for(
        replace(make_job(project_id, attempts=1), project_id=project_id)
    )

    assert selected is paid
    record = await health.get_or_create(project_id, EngineId.QWENLOOP)
    assert record.conformance_ok is False


async def test_every_enabled_local_engine_is_refreshed_not_just_qwenloop() -> None:
    health = EngineHealthService(FakeEngineHealthRepository())
    project_id = uuid4()
    qwen = _LocalAdapter(EngineId.QWENLOOP)
    claude_local = _LocalAdapter(EngineId.CLAUDELOOP_LOCAL)
    provider = _local_provider(
        health,
        {EngineId.QWENLOOP: qwen, EngineId.CLAUDELOOP_LOCAL: claude_local},
        local_engines=(EngineId.QWENLOOP, EngineId.CLAUDELOOP_LOCAL),
    )

    selected = await provider.select_for(
        replace(make_job(project_id, attempts=1), project_id=project_id)
    )

    assert selected in (qwen, claude_local)
    assert (qwen.preflights, claude_local.preflights) == (1, 1)


async def test_a_local_engine_outside_the_pool_is_neither_preflighted_nor_selected() -> None:
    """A switch that is on, narrowed away by `--engines`, and an enabled engine this
    worker has no adapter for: neither costs a `doctor` run, neither blocks selection."""
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    paid = _Adapter(EngineId.CLAUDELOOP)
    narrowed = _LocalAdapter(EngineId.QWENLOOP)
    provider = _local_provider(
        health,
        {EngineId.CLAUDELOOP: paid, EngineId.QWENLOOP: narrowed},
        local_engines=(EngineId.QWENLOOP, EngineId.CLAUDELOOP_LOCAL),
        allow_list=frozenset({EngineId.CLAUDELOOP}),
    )

    selected = await provider.select_for(
        replace(make_job(project_id, attempts=1), project_id=project_id)
    )

    assert selected is paid
    assert narrowed.preflights == 0


async def test_verify_of_a_sovereign_engines_work_goes_paid_side_when_it_is_the_only_one() -> None:
    """claudeloop-local is paid-side (ADR-0137): it ties with claudeloop in the paid tier,
    and neither shares qwenloop's local tier."""
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    claude_local = _LocalAdapter(EngineId.CLAUDELOOP_LOCAL)
    paid = _Adapter(EngineId.CLAUDELOOP)
    provider = _local_provider(
        health,
        {
            EngineId.CLAUDELOOP: paid,
            EngineId.QWENLOOP: _LocalAdapter(EngineId.QWENLOOP),
            EngineId.CLAUDELOOP_LOCAL: claude_local,
        },
        local_engines=(EngineId.QWENLOOP, EngineId.CLAUDELOOP_LOCAL),
    )
    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "qwenloop"},
    )

    assert await provider.select_for(job) is paid


async def test_verify_falls_back_to_paid_when_the_implementer_is_the_only_local_engine() -> None:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    paid = _Adapter(EngineId.CLAUDELOOP)
    provider = _local_provider(
        health,
        {EngineId.CLAUDELOOP: paid, EngineId.QWENLOOP: _LocalAdapter(EngineId.QWENLOOP)},
        local_engines=(EngineId.QWENLOOP,),
    )
    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "qwenloop"},
    )

    assert await provider.select_for(job) is paid


async def test_a_qwenloop_only_pool_still_verifies_its_own_work() -> None:
    """#179's waiver survives the tiering: a sovereign single-engine pool reviews its own
    diff rather than deferring forever."""
    health = EngineHealthService(FakeEngineHealthRepository())
    project_id = uuid4()
    qwen = _LocalAdapter(EngineId.QWENLOOP)
    provider = _local_provider(
        health,
        {EngineId.QWENLOOP: qwen},
        local_engines=(EngineId.QWENLOOP,),
        allow_list=frozenset({EngineId.QWENLOOP}),
    )
    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "qwenloop"},
    )

    assert await provider.select_for(job) is qwen


# ── RotationRecordingHandler ─────────────────────────────────────────────────


class _FixedInner:
    def __init__(self, outcome: Queue.Outcome) -> None:
        self._outcome = outcome

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        return self._outcome


async def _recording(
    outcome: Queue.Outcome,
) -> tuple[RotationRecordingHandler, EngineHealthService, object]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    handler = RotationRecordingHandler(
        inner=_FixedInner(outcome),
        health=health,
        project_id=project_id,  # type: ignore[arg-type]
        engine_id=EngineId.CLAUDELOOP,
    )
    return handler, health, project_id


async def test_success_closes_the_circuit_and_records() -> None:
    handler, health, project_id = await _recording(Success())

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert isinstance(outcome, Success)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "closed"
    assert record.consecutive_fail == 0


async def test_capacity_defer_opens_the_circuit_with_the_defer_deadline() -> None:
    retry_at = NOW + timedelta(minutes=5)
    handler, health, project_id = await _recording(Defer(retry_at, "capacity", capacity=True))

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert isinstance(outcome, Defer)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "open"
    assert record.resets_at == retry_at


async def test_capacity_state_forbidden_maps_to_authentication_failed() -> None:
    """A 403/forbidden capacity_state maps to AuthenticationFailed (no resets_at)."""
    retry_at = NOW + timedelta(minutes=5)
    handler, health, project_id = await _recording(
        Defer(retry_at, "capacity", capacity=True, capacity_state="forbidden")
    )

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert isinstance(outcome, Defer)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "open"
    assert record.capacity_state == "AuthenticationFailed"
    # AuthenticationFailed has no resets_at and no probe_next_at
    assert record.resets_at is None
    assert record.probe_next_at is None


@pytest.mark.parametrize("failure_class", [FailureClass.WORK, FailureClass.VIBEY])
async def test_work_and_vibey_failures_record_nothing(failure_class: FailureClass) -> None:
    """The code being wrong, or vibey being wrong, is never the engine's fault."""
    handler, health, project_id = await _recording(Failure(failure_class, "nope"))

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert isinstance(outcome, Failure)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "closed"
    assert record.consecutive_fail == 0
    assert record.selected_count == 0


async def test_an_engine_failure_is_recorded_against_the_engine() -> None:
    handler, health, project_id = await _recording(Failure(FailureClass.ENGINE, "exit 137"))

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert outcome == Failure(FailureClass.ENGINE, "exit 137")
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.consecutive_fail == 1
    assert record.circuit == "closed"


async def test_the_third_engine_failure_opens_the_circuit_with_a_probe_time() -> None:
    handler, health, project_id = await _recording(Failure(FailureClass.ENGINE, "exit 137"))

    for _ in range(3):
        await handle_leased(handler, make_job(uuid4()))

    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "open"
    assert record.consecutive_fail == 3
    assert record.probe_next_at is not None


def test_requirement_excluded_engine_ids_are_honored() -> None:
    """The wind-down follow-up's durable "never back to the engine that
    wound down" constraint rides on the job requirement."""
    job = replace(_implement_job(attempts=1), requirement={"excluded_engine_ids": ["claudeloop"]})

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.excluded == frozenset({EngineId.CLAUDELOOP})
    assert inputs.affinity is None


def test_requirement_exclusion_suppresses_same_tier_affinity() -> None:
    job = replace(
        _implement_job(attempts=2, assigned_engine="claudeloop"),
        requirement={"excluded_engine_ids": ("claudeloop",)},
    )

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.excluded == frozenset({EngineId.CLAUDELOOP})
    assert inputs.affinity is None


def test_requirement_exclusion_composes_with_the_verify_implementer_rule() -> None:
    job = replace(
        make_job(uuid4(), attempts=1),
        kind="build.verify",
        requirement={
            "implementer_engine_id": "codexloop",
            "excluded_engine_ids": ["claudeloop"],
        },
    )

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.excluded == frozenset({EngineId.CODEXLOOP, EngineId.CLAUDELOOP})


def test_non_list_excluded_engine_ids_are_ignored() -> None:
    job = replace(_implement_job(attempts=1), requirement={"excluded_engine_ids": "claudeloop"})

    inputs = EngineSelection.selection_inputs_for_job(job)

    assert inputs.requirement.excluded == frozenset()


async def test_non_capacity_defer_never_opens_the_circuit() -> None:
    """Caught live: verify-repair waits are Defers too, and recording them
    as capacity rejections opened both engines' circuits and stalled the
    project on "No engines meet requirements"."""
    retry_at = NOW + timedelta(minutes=10)
    handler, health, project_id = await _recording(Defer(retry_at, "repair in flight"))

    outcome = await handle_leased(handler, make_job(uuid4()))

    assert isinstance(outcome, Defer)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "closed"
    assert record.resets_at is None


class _SpySelector(EngineSelector):
    """The real selector, recording what it was asked."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.asked: list[tuple[JobRequirement, frozenset[EngineId] | None]] = []

    async def select_engine(  # type: ignore[no-untyped-def,override]
        self, project_id, requirement, allow_list=None, **kwargs
    ):
        self.asked.append((requirement, allow_list))
        return await super().select_engine(project_id, requirement, allow_list, **kwargs)


class _Guard:
    def __init__(self, restriction: FailoverRestriction | None) -> None:
        self.restriction_ = restriction
        self.asked: list[UUID] = []

    async def restriction(self, project_id: UUID) -> FailoverRestriction | None:
        self.asked.append(project_id)
        return self.restriction_


class _Prober:
    def __init__(self) -> None:
        self.ticks: list[UUID] = []

    async def tick(self, project_id: UUID) -> EngineProbeOutcome:
        self.ticks.append(project_id)
        return EngineProbeOutcome("idle")


async def _failover_provider(
    engines: list[EngineId],
    *,
    restriction: FailoverRestriction | None,
    pool: list[EngineId] | None = None,
    open_circuit: EngineId | None = None,
    prober: _Prober | None = None,
) -> tuple[SelectingEngineProvider, _SpySelector, _Guard, FakeJobRepository, UUID]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    for engine_id in engines:
        await repo.upsert(_healthy_record(project_id, engine_id))
    health = EngineHealthService(repo)
    if open_circuit is not None:
        await health.record_capacity_rejection(
            # The health service reads the real clock, so the window must outlast it.
            project_id,
            open_circuit,
            WindowExhausted(resets_at=datetime(2099, 1, 1, tzinfo=UTC)),
        )
    selector = _SpySelector(
        health_service=health,
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    jobs = FakeJobRepository()
    guard = _Guard(restriction)
    provider = SelectingEngineProvider(
        selector=selector,
        health=health,
        adapters={engine_id: _Adapter(engine_id) for engine_id in (pool or engines)},
        jobs=jobs,
        ledger=_ledger(),
        clock=FixedClock(),
        owner="w1",
        failover=guard,
        failover_prober=prober,
    )
    return provider, selector, guard, jobs, project_id


async def _select_job(
    provider: SelectingEngineProvider,
    jobs: FakeJobRepository,
    project_id: UUID,
    **overrides: object,
) -> EngineId:
    from vibey.domain.engine.models.job_state import JobState

    job = replace(
        make_job(project_id, attempts=1),
        project_id=project_id,
        lease_owner="w1",
        state=JobState.LEASED,
        **overrides,  # type: ignore[arg-type]
    )
    jobs._jobs[job.id] = job
    return (await provider.select_for(job)).descriptor.engine_id


PAID_PAIR = [EngineId.CLAUDELOOP, EngineId.CODEXLOOP]


async def test_an_active_failover_confines_selection_to_its_target_at_its_effort() -> None:
    restriction = FailoverRestriction(EngineId.CODEXLOOP, Effort.ULTRA)
    provider, selector, _, jobs, project_id = await _failover_provider(
        PAID_PAIR, restriction=restriction
    )

    chosen = [await _select_job(provider, jobs, project_id) for _ in range(4)]

    assert chosen == [EngineId.CODEXLOOP] * 4  # unconfined, SWRR alternates between the two
    for requirement, allow_list in selector.asked:
        assert requirement.effort is Effort.ULTRA
        assert allow_list == frozenset({EngineId.CODEXLOOP})


async def test_selection_is_untouched_while_no_failover_is_active() -> None:
    provider, selector, guard, jobs, project_id = await _failover_provider(
        PAID_PAIR, restriction=None
    )

    chosen = {await _select_job(provider, jobs, project_id) for _ in range(4)}

    assert chosen == set(PAID_PAIR)
    assert guard.asked == [project_id] * 4
    for requirement, allow_list in selector.asked:
        assert requirement.effort is Effort.LOW and allow_list == frozenset(PAID_PAIR)


async def test_a_target_outside_the_pool_is_never_selected_for_a_failover() -> None:
    restriction = FailoverRestriction(EngineId.GPTOSSLOOP, Effort.ULTRA)
    provider, selector, _, jobs, project_id = await _failover_provider(
        [*PAID_PAIR, EngineId.GPTOSSLOOP], restriction=restriction, pool=PAID_PAIR
    )

    chosen = await _select_job(provider, jobs, project_id)

    assert chosen in PAID_PAIR
    assert [allow for _, allow in selector.asked] == [frozenset(PAID_PAIR)]


async def test_a_failover_never_strands_a_project_whose_target_cannot_take_the_job() -> None:
    restriction = FailoverRestriction(EngineId.CODEXLOOP, Effort.ULTRA)
    provider, selector, _, jobs, project_id = await _failover_provider(
        PAID_PAIR, restriction=restriction, open_circuit=EngineId.CODEXLOOP
    )

    chosen = await _select_job(provider, jobs, project_id)

    assert chosen is EngineId.CLAUDELOOP  # normal rotation, not "No engines meet requirements"
    assert [allow for _, allow in selector.asked] == [
        frozenset({EngineId.CODEXLOOP}),
        frozenset(PAID_PAIR),
    ]


async def test_a_confined_selection_still_honours_the_jobs_own_exclusions() -> None:
    """A diff review excludes the engine that implemented the item; a failover whose target
    is that engine gives way to normal rotation rather than review the work by its author."""
    restriction = FailoverRestriction(EngineId.CODEXLOOP, Effort.ULTRA)
    provider, selector, _, jobs, project_id = await _failover_provider(
        PAID_PAIR, restriction=restriction
    )

    chosen = await _select_job(
        provider,
        jobs,
        project_id,
        kind="build.verify",
        requirement={"implementer_engine_id": "codexloop"},
    )

    assert chosen is EngineId.CLAUDELOOP
    assert selector.asked[0][0].excluded == frozenset({EngineId.CODEXLOOP})


async def test_the_failover_is_looked_at_before_each_selection() -> None:
    prober = _Prober()
    provider, _, _, jobs, project_id = await _failover_provider(
        PAID_PAIR, restriction=None, prober=prober
    )

    await _select_job(provider, jobs, project_id)
    await _select_job(provider, jobs, project_id)

    assert prober.ticks == [project_id, project_id]


class _Coordinator:
    """An `EngineFailoverCoordinatorInterface` that answers as scripted and says what it saw."""

    def __init__(self, reaction: EngineFailoverReaction) -> None:
        self.reaction = reaction
        self.seen: list[tuple[JobRecord, EngineId, EngineCapacity.CapacityState]] = []

    async def on_capacity_rejection(
        self, job: JobRecord, *, engine_id: EngineId, capacity: EngineCapacity.CapacityState
    ) -> EngineFailoverReaction:
        self.seen.append((job, engine_id, capacity))
        return self.reaction


async def _failing_over(
    outcome: Queue.Outcome, reaction: EngineFailoverReaction
) -> tuple[Queue.Outcome, _Coordinator, EngineHealthService, object]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    coordinator = _Coordinator(reaction)
    handler = RotationRecordingHandler(
        inner=_FixedInner(outcome),
        health=health,
        project_id=project_id,
        engine_id=EngineId.CLAUDELOOP,
        failover=coordinator,
    )
    job = make_job(project_id)
    return await handle_leased(handler, job), coordinator, health, project_id


async def test_a_capacity_defer_is_offered_to_the_failover_and_stays_a_defer_when_it_fails_over() -> (
    None
):
    retry_at = NOW + timedelta(minutes=5)
    defer = Defer(retry_at, "capacity", capacity=True, capacity_state="credits_exhausted")

    outcome, coordinator, health, project_id = await _failing_over(
        defer, EngineFailoverReaction("failed_over")
    )

    assert outcome == defer
    ((job, engine_id, capacity),) = coordinator.seen
    assert job.project_id == project_id and engine_id is EngineId.CLAUDELOOP
    assert capacity == CreditsExhausted()
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "open"  # the circuit opens first, whatever the failover says


@pytest.mark.parametrize("result", ["none", "skipped", "already"])
async def test_a_failover_that_has_nothing_to_add_leaves_the_defer_alone(result: str) -> None:
    defer = Defer(NOW + timedelta(minutes=5), "capacity", capacity=True)

    outcome, coordinator, _, _ = await _failing_over(defer, EngineFailoverReaction(result))

    assert outcome == defer and len(coordinator.seen) == 1


async def test_a_failover_whose_gate_needs_a_person_parks_the_job_instead_of_deferring() -> None:
    request = HumanGateRequest(kind="failover_gate_failed", prompt="how should it proceed?")
    defer = Defer(NOW + timedelta(minutes=5), "capacity", capacity=True)

    outcome, _, health, project_id = await _failing_over(
        defer, EngineFailoverReaction("parked", gate=request)
    )

    assert outcome == Park(request)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.circuit == "open"


@pytest.mark.parametrize(
    "outcome",
    [
        Success(),
        Defer(NOW + timedelta(minutes=10), "repair in flight"),
        Failure(FailureClass.ENGINE, "boom"),
    ],
)
async def test_only_a_capacity_defer_is_offered_to_the_failover(outcome: Queue.Outcome) -> None:
    result, coordinator, _, _ = await _failing_over(outcome, EngineFailoverReaction("parked"))

    assert result == outcome and coordinator.seen == []


async def test_a_capacity_rejected_diff_review_opens_the_reviewers_circuit(
    tmp_path: Path,
) -> None:
    """#215, end to end through the real verify handler: the reviewer that
    ran out must have its circuit opened, or the next claim selects the
    same exhausted engine for the same verify job again."""
    from tests.application.test_build_verify_handler import (
        _capacity_rejected_review,
    )
    from tests.application.test_build_verify_handler import (
        _job as _verify_job,
    )
    from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )
    from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP))
    health = EngineHealthService(repo)
    handler = RotationRecordingHandler(
        inner=BuildVerifyHandler(
            worktrees=InMemoryWorktrees(tmp_path),
            gates=ScriptedGateRunner(),
            reviewer=ScriptedEngine(
                descriptor=ClaudeloopLocalDescriptors.CODEXLOOP,
                base_dir=tmp_path / "engine",
                script=_capacity_rejected_review(),
            ),
            ledger=LedgerViews.build(InMemoryLedgerRepository(None)),
            jobs=FakeJobRepository(),
            clock=FixedClock(),
        ),
        health=health,
        project_id=project_id,
        engine_id=EngineId.CODEXLOOP,
    )

    outcome = await handle_leased(
        handler,
        _verify_job(project_id=project_id, requirement={"implementer_engine_id": "claudeloop"}),
    )

    assert isinstance(outcome, Defer)
    assert outcome.capacity is True
    record = await health.get_or_create(project_id, EngineId.CODEXLOOP)
    assert record.circuit == "open"
    assert record.capacity_state == "CreditsExhausted"
    # CreditsExhausted deliberately carries no resets_at (ADR-0040): the
    # type system forbids inventing a deadline; the probe is exponential.
    assert record.resets_at is None
    assert record.probe_next_at is not None


async def test_the_selecting_provider_satisfies_the_engine_provider_protocol() -> None:
    """ADR-0016: `pool` -- the surface `BuildVerifyHandler` reads to apply the
    independence waiver -- is declared on a protocol in
    `application/interfaces/`, not invented by its one implementation."""
    from vibey.application.engine.services.interfaces.engine_provider_interface import (
        EngineProviderInterface,
    )

    provider, _, _, _ = await _provider([EngineId.CLAUDELOOP])

    assert isinstance(provider, EngineProviderInterface)
    assert provider.pool == frozenset({EngineId.CLAUDELOOP})


# ── SpendMeteringLedger: per-job spend, by the brake's own rule (#209) ──────────


class _ForwardedCalls:
    """What the meter passed on, including events the real view would not ledger."""

    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def record(self, **kwargs: object) -> None:
        self.calls.append(kwargs)


def _engine_event(kind: str, **payload: object) -> EngineEvent:
    return EngineEvent(kind=kind, at=NOW, payload=payload)


async def _record(ledger: BuildLedgerInterface, event: EngineEvent, **overrides: object) -> None:
    kwargs: dict[str, object] = {
        "project_id": uuid4(),
        "cycle": 2,
        "job_id": uuid4(),
        "engine_id": EngineId.CLAUDELOOP,
        "correlation_id": uuid4(),
        "causation_id": uuid4(),
        "event": event,
    }
    kwargs.update(overrides)
    await ledger.record(**kwargs)  # type: ignore[arg-type]


async def test_the_meter_forwards_every_event_unchanged_and_in_order() -> None:
    inner = _ForwardedCalls()
    meter = SpendMeteringLedger(inner)
    events = [
        _engine_event("SessionSeeded", seed_digest="x"),
        _engine_event("TurnCompleted", cost_usd=0.01),
        _engine_event("NotAKindVibeyKnows", cost_usd=9.0),
        _engine_event("VerdictRendered", complete=True),
    ]
    project_id, job_id, correlation_id, causation_id = uuid4(), uuid4(), uuid4(), uuid4()

    for event in events:
        await meter.record(
            project_id=project_id,
            cycle=2,
            job_id=job_id,
            engine_id=EngineId.CODEXLOOP,
            correlation_id=correlation_id,
            causation_id=causation_id,
            event=event,
        )
    await meter.record(
        project_id=project_id,
        cycle=2,
        job_id=job_id,
        engine_id=None,
        correlation_id=correlation_id,
        event=events[0],
    )

    assert [call["event"] for call in inner.calls] == [*events, events[0]]
    assert inner.calls[0] == {
        "project_id": project_id,
        "cycle": 2,
        "job_id": job_id,
        "engine_id": EngineId.CODEXLOOP,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "event": events[0],
    }
    assert inner.calls[-1]["causation_id"] is None
    assert inner.calls[-1]["engine_id"] is None


async def test_the_meter_sums_spend_by_the_one_ledger_spend_rule() -> None:
    meter = SpendMeteringLedger(LedgerViews.build(InMemoryLedgerRepository(None)))

    for event in (
        _engine_event("TurnCompleted", cost_usd=0.25),
        _engine_event("TurnCompleted"),  # chatter.assistant: a turn, no cost
        _engine_event("TurnCompleted", cost_usd=True),  # a bool is not a dollar
        _engine_event("TurnCompleted", cost_usd="n/a"),
        _engine_event("BudgetSpent", dollars=0.5, turns=2),
        _engine_event("BudgetSpent", headroom=0.9),  # capacity chatter
        _engine_event("VerdictRendered", cost_usd=100.0),  # not a spend kind
    ):
        await _record(meter, event)

    assert meter.dollars == pytest.approx(0.75)
    assert isinstance(meter, SpendMeteringLedgerInterface)


async def test_the_meter_records_cost_spend_telemetry() -> None:
    project_id = uuid4()
    metrics = TelemetryMetrics()
    meter = SpendMeteringLedger(LedgerViews.build(InMemoryLedgerRepository(None)), metrics=metrics)

    await meter.record(
        project_id=project_id,
        cycle=2,
        job_id=uuid4(),
        engine_id=EngineId.CLAUDELOOP,
        correlation_id=uuid4(),
        event=_engine_event("BudgetSpent", dollars=0.5, turns=1),
    )

    assert metrics.export_metrics(project_id)["cost_spend"] == {"claudeloop": 0.5}


async def test_the_meter_never_counts_an_event_the_ledger_refused() -> None:
    ledger = InMemoryLedgerRepository(None)
    ledger.fail_next_append(RuntimeError("ledger append failed"))
    meter = SpendMeteringLedger(LedgerViews.build(ledger))

    with pytest.raises(RuntimeError, match="append failed"):
        await _record(meter, _engine_event("TurnCompleted", cost_usd=1.0))

    assert meter.dollars == 0.0


async def test_the_meters_spend_rule_is_a_constructor_argument() -> None:
    class FlatRule:
        def spend_of(self, event: object) -> PhaseSpend | None:
            return None  # the meter sees engine events, never ledger events

        def spend_of_payload(self, kind: str, payload: object) -> PhaseSpend | None:
            return PhaseSpend(dollars=1.5)

    meter = SpendMeteringLedger(
        LedgerViews.build(InMemoryLedgerRepository(None)), spend_rule=FlatRule()
    )

    await _record(meter, _engine_event("SessionSeeded"))

    assert meter.dollars == 1.5


# ── RotationRecordingHandler charges the meter to the engine ─────────────────


class _Meter:
    def __init__(self, dollars: float) -> None:
        self.dollars = dollars
        self.calls: list[EngineEvent] = []

    async def record(self, **kwargs: object) -> None:
        self.calls.append(kwargs["event"])  # type: ignore[arg-type]


class _RaisingInner:
    async def handle(self, job: JobRecord) -> Queue.Outcome:
        raise RuntimeError("handler blew up")


async def _metered(
    inner: object, meter: _Meter | None
) -> tuple[RotationRecordingHandler, EngineHealthService, object]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    handler = RotationRecordingHandler(
        inner=inner,  # type: ignore[arg-type]
        health=health,
        project_id=project_id,  # type: ignore[arg-type]
        engine_id=EngineId.CLAUDELOOP,
        meter=meter,
    )
    return handler, health, project_id


@pytest.mark.parametrize(
    "outcome",
    [
        Success(),
        Failure(FailureClass.WORK, "tests failed"),
        Failure(FailureClass.ENGINE, "exit 137"),
        Defer(NOW + timedelta(minutes=5), "capacity", capacity=True),
        Defer(NOW + timedelta(minutes=5), "repair in flight"),
    ],
    ids=["success", "work-failure", "engine-failure", "capacity-defer", "plain-defer"],
)
async def test_the_jobs_spend_is_charged_to_the_engine_however_it_ends(
    outcome: Queue.Outcome,
) -> None:
    handler, health, project_id = await _metered(_FixedInner(outcome), _Meter(0.03))

    assert await handle_leased(handler, make_job(uuid4())) == outcome

    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.cost_usd_cycle == pytest.approx(0.03)


async def test_spend_is_charged_even_when_the_handler_raises() -> None:
    """The money was spent whether or not vibey then crashed, and the
    handler's own exception still reaches the worker unchanged."""
    handler, health, project_id = await _metered(_RaisingInner(), _Meter(0.02))

    with pytest.raises(RuntimeError, match="handler blew up"):
        await handle_leased(handler, make_job(uuid4()))

    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.cost_usd_cycle == pytest.approx(0.02)


@pytest.mark.parametrize("dollars", [0.0, -1.0, float("nan"), float("inf")])
async def test_a_meter_with_nothing_chargeable_writes_no_spend(dollars: float) -> None:
    handler, health, project_id = await _metered(_FixedInner(Success()), _Meter(dollars))

    await handle_leased(handler, make_job(uuid4()))

    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.cost_usd_cycle == 0.0
    assert record.circuit == "closed"  # the outcome itself is still recorded


async def test_without_a_meter_no_spend_is_charged() -> None:
    handler, health, project_id = await _metered(_FixedInner(Success()), None)

    await handle_leased(handler, make_job(uuid4()))

    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)  # type: ignore[arg-type]
    assert record.cost_usd_cycle == 0.0


async def test_a_real_implement_run_charges_its_engine_through_the_meter(
    tmp_path: Path,
) -> None:
    """The whole path in one: ScriptedEngine's default run reports $0.01 on
    its TurnCompleted, BuildImplementHandler writes through the meter, and the
    wrapper charges it -- where it used to read $0.00 forever (#209)."""
    from tests.application.test_build_implement_handler import (
        _job as _implement_item,
    )
    from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )
    from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    health = EngineHealthService(repo)
    ledger = InMemoryLedgerRepository(None)
    meter = SpendMeteringLedger(LedgerViews.build(ledger))
    jobs = FakeJobRepository()
    handler = RotationRecordingHandler(
        inner=BuildImplementHandler(
            worktrees=InMemoryWorktrees(tmp_path),
            provisioner=RecordingProvisioner(),
            engine=ScriptedEngine(
                descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "engine"
            ),
            ledger=meter,
            jobs=jobs,
            clock=FixedClock(),
        ),
        health=health,
        project_id=project_id,
        engine_id=EngineId.CLAUDELOOP,
        meter=meter,
    )

    item = _implement_item(project_id=project_id)
    jobs.adopt(item)  # the wrapper hides the inner handler's queue from `handle_leased`
    outcome = await handler.handle(item)

    assert isinstance(outcome, Success)
    assert any(event.kind == "TurnCompleted" for event in ledger.events)
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)
    assert record.cost_usd_cycle == pytest.approx(0.01)


# ── paid-engine auth refresh (the 24h dropout) ───────────────────────────────


class _WallClock:
    """The selector judges AUTH_TTL against the wall clock; so must these tests."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class _PaidAdapter(_Adapter):
    """A paid engine whose login check passes (or not), counting how often it is asked."""

    def __init__(self, engine_id: EngineId, *, auth_ok: bool = True) -> None:
        super().__init__(engine_id)
        self.auth_ok = auth_ok
        self.preflights = 0

    async def preflight(self):  # type: ignore[no-untyped-def]
        from vibey.application.engine.contracts.preflight_result import PreflightResult

        self.preflights += 1
        return PreflightResult(installed=True, version="1.0.0", auth_ok=self.auth_ok)


async def _paid_provider(
    adapter: _PaidAdapter, *, auth_age: timedelta, local: _LocalAdapter | None = None
) -> tuple[SelectingEngineProvider, EngineHealthService, object]:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    engine_id = adapter.descriptor.engine_id
    await repo.upsert(
        _healthy_record(project_id, engine_id, auth_ok_at=datetime.now(UTC) - auth_age)
    )
    health = EngineHealthService(repo)
    adapters: dict[EngineId, _Adapter] = {engine_id: adapter}
    if local is not None:
        adapters[local.descriptor.engine_id] = local
    provider = SelectingEngineProvider(
        selector=EngineSelector(
            health_service=health,
            cursor_repository=FakeRotationCursorRepository(),
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
        ),
        health=health,
        adapters=adapters,
        jobs=FakeJobRepository(),
        ledger=_ledger(),
        clock=_WallClock(),
        owner="w1",
        local_engines=() if local is None else (local.descriptor.engine_id,),
    )
    return provider, health, project_id


def _job_for(project_id: object) -> JobRecord:
    return replace(make_job(project_id, attempts=1), project_id=project_id)  # type: ignore[arg-type]


async def test_a_paid_engine_whose_login_aged_out_is_rechecked_and_selected() -> None:
    """Paid engines' login was refreshed only at worker startup, so a worker up for 24h
    stopped selecting them and deferred engine work every five minutes, forever."""
    paid = _PaidAdapter(EngineId.CLAUDELOOP)
    provider, health, project_id = await _paid_provider(paid, auth_age=timedelta(hours=25))

    selected = await provider.select_for(_job_for(project_id))

    assert selected is paid
    assert paid.preflights == 1
    record = await health.get_or_create(project_id, EngineId.CLAUDELOOP)
    assert record.auth_ok_at is not None
    assert datetime.now(UTC) - record.auth_ok_at < timedelta(minutes=1)
    assert record.conformance_ok  # a login check never grants or revokes conformance


async def test_a_login_past_half_its_life_is_refreshed_before_it_lapses() -> None:
    paid = _PaidAdapter(EngineId.CLAUDELOOP)
    provider, _health, project_id = await _paid_provider(paid, auth_age=timedelta(hours=13))

    await provider.select_for(_job_for(project_id))

    assert paid.preflights == 1


async def test_a_fresh_login_is_not_rechecked() -> None:
    paid = _PaidAdapter(EngineId.CLAUDELOOP)
    provider, _health, project_id = await _paid_provider(paid, auth_age=timedelta(hours=1))

    await provider.select_for(_job_for(project_id))

    assert paid.preflights == 0


async def test_a_failing_login_asks_a_person_and_is_checked_again_next_time() -> None:
    """A failed login is not fixed by waiting, so each job that meets it parks; the next
    selection, after the answer, checks the login again."""
    paid = _PaidAdapter(EngineId.CLAUDELOOP, auth_ok=False)
    provider, _health, project_id = await _paid_provider(paid, auth_age=timedelta(hours=25))

    for _ in range(3):
        with pytest.raises(NoUsableEngine):
            await provider.select_for(_job_for(project_id))

    assert paid.preflights == 3


async def test_local_engines_are_not_rechecked_twice() -> None:
    """Local engines already get a fresh doctor on every selection."""
    local = _LocalAdapter(EngineId.QWENLOOP, ready=False)
    paid = _PaidAdapter(EngineId.CLAUDELOOP)
    provider, health, project_id = await _paid_provider(
        paid, auth_age=timedelta(hours=1), local=local
    )
    await health.record_preflight(
        project_id,
        EngineId.QWENLOOP,
        await local.preflight(),
    )
    local.preflights = 0

    await provider.select_for(_job_for(project_id))

    assert local.preflights == 1


# ── EngineSelected (vibey#640) ───────────────────────────────────────────────


def _selections(repository: InMemoryLedgerRepository) -> list[dict[str, object]]:
    return [
        dict(event.payload)
        for event in repository.events
        if event.kind is EventKind.ENGINE_SELECTED
    ]


async def test_a_selection_ledgers_its_candidates_weights_and_winner() -> None:
    ledger = InMemoryLedgerRepository(None)
    provider, _, _, project_id = await _provider(
        [EngineId.CLAUDELOOP, EngineId.CODEXLOOP], repository=ledger
    )

    adapter = await provider.select_for(_job_for(project_id))

    (payload,) = _selections(ledger)
    assert payload["outcome"] == "selected"
    assert payload["winner"] == adapter.descriptor.engine_id.value
    assert payload["pool"] == ["claudeloop", "codexloop"]
    candidates = payload["candidates"]
    assert isinstance(candidates, list)
    assert sorted(c["engine_id"] for c in candidates) == ["claudeloop", "codexloop"]
    for candidate in candidates:
        recomputed = Candidate(
            engine_id=EngineId(candidate["engine_id"]),
            base_weight=candidate["base_weight"],
            current=candidate["current"],
            order=candidate["order"],
            health_factor=candidate["health_factor"],
            fidelity_factor=candidate["fidelity_factor"],
            cost_factor=candidate["cost_factor"],
            affinity_factor=candidate["affinity_factor"],
            tier=EngineTier(candidate["tier"]),
        )
        assert candidate["effective_weight"] == recomputed.effective_weight


async def test_no_eligible_engine_ledgers_the_refused_selection_then_defers() -> None:
    ledger = InMemoryLedgerRepository(None)
    provider, _, _, project_id = await _provider([], repository=ledger)

    with pytest.raises(CapacityDeferred) as excinfo:
        await provider.select_for(_job_for(project_id))

    (payload,) = _selections(ledger)
    assert payload["outcome"] == "no_eligible_engine"
    assert payload["winner"] is None
    assert payload["candidates"] == []
    assert payload["detail"] == excinfo.value.detail


async def test_a_winner_without_an_adapter_ledgers_then_defers() -> None:
    ledger = InMemoryLedgerRepository(None)
    provider = SelectingEngineProvider(
        selector=_SelectsAnEngineWithNoAdapter(),  # type: ignore[arg-type]
        health=EngineHealthService(FakeEngineHealthRepository()),
        adapters={EngineId.CLAUDELOOP: _Adapter(EngineId.CLAUDELOOP)},
        jobs=FakeJobRepository(),
        ledger=_ledger(ledger),
        clock=FixedClock(),
        owner="w1",
    )

    with pytest.raises(CapacityDeferred):
        await provider.select_for(_job_for(uuid4()))

    (payload,) = _selections(ledger)
    assert payload["outcome"] == "no_adapter"
    assert payload["winner"] == "qwenloop"
    assert payload["candidates"] == []


async def test_a_selection_event_is_vibeys_own_in_the_build_phase_with_no_capacity() -> None:
    ledger = InMemoryLedgerRepository(None)
    provider, _, _, project_id = await _provider([EngineId.CLAUDELOOP], repository=ledger)
    job = _job_for(project_id)

    await provider.select_for(job)

    (event,) = [e for e in ledger.events if e.kind is EventKind.ENGINE_SELECTED]
    assert (event.phase, event.cycle, event.job_id, event.engine_id) == (
        Phase.BUILD,
        job.cycle,
        job.id,
        None,
    )
    assert event.payload["attempt"] == job.attempts
    text = json.dumps(dict(event.payload))
    assert not any(key in text for key in ("resets_at", "capacity_state", "credits"))


async def test_a_switched_on_engine_nobody_named_is_not_chosen_and_the_gate_says_so() -> None:
    """ADR-0143: with the paid engine's login broken, the sovereign engine that was only
    switched on does not take the job, and the reason names how to choose it."""
    paid = _PaidAdapter(EngineId.CLAUDELOOP, auth_ok=False)
    local = _LocalAdapter(EngineId.QWENLOOP)
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    stale = datetime.now(UTC) - timedelta(hours=25)
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP, auth_ok_at=stale))
    provider = _local_provider(
        EngineHealthService(repo),
        {EngineId.CLAUDELOOP: paid, EngineId.QWENLOOP: local},
        local_engines=(EngineId.QWENLOOP,),
        standby=frozenset({EngineId.QWENLOOP}),
    )

    assert provider.pool == frozenset({EngineId.CLAUDELOOP})
    with pytest.raises(NoUsableEngine, match="qwenloop is switched on but not chosen"):
        await provider.select_for(_job_for(project_id))


async def test_a_login_that_still_fails_is_not_probed_again_within_the_interval() -> None:
    """While another engine only has an open circuit the job defers, and the failing login
    is not probed on every claim."""
    paid = _PaidAdapter(EngineId.CLAUDELOOP, auth_ok=False)
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    stale = datetime.now(UTC) - timedelta(hours=25)
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP, auth_ok_at=stale))
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP, circuit="open"))
    provider = _local_provider(
        EngineHealthService(repo),
        {EngineId.CLAUDELOOP: paid, EngineId.CODEXLOOP: _Adapter(EngineId.CODEXLOOP)},
        local_engines=(),
        clock=_WallClock(),
    )

    for _ in range(3):
        with pytest.raises(CapacityDeferred):
            await provider.select_for(_job_for(project_id))

    assert paid.preflights == 1
