# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for application/engine_selector.py — the first production caller
of domain/rotation.select()."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from tests.fakes.engines import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    FixedEvidenceWeights,
)
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.engine_selector_interface import (
    EngineSelectorInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)


def _healthy_record(
    project_id: object, engine_id: EngineId, **overrides: object
) -> EngineHealthRecord:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "project_id": project_id,
        "engine_id": engine_id,
        "installed": True,
        "version": "1.0.0",
        "conformance_ok": True,
        "conformance_at": now,
        "auth_ok_at": now,
        "circuit": "closed",
        "capacity_state": None,
        "resets_at": None,
        "probe_next_at": None,
        "probe_attempt": 0,
        "consecutive_fail": 0,
        "ewma_failure": 0.0,
        "cost_usd_cycle": 0.0,
        "selected_count": 0,
    }
    defaults.update(overrides)
    return EngineHealthRecord(**defaults)  # type: ignore[arg-type]


async def _setup(
    engines: list[EngineId] | None = None,
    **health_overrides: object,
) -> tuple[EngineSelector, object]:
    engines = engines or [EngineId.CLAUDELOOP, EngineId.CODEXLOOP]
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    for eid in engines:
        await repo.upsert(_healthy_record(project_id, eid, **health_overrides))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    return selector, project_id


async def test_select_engine_returns_an_engine() -> None:
    selector, project_id = await _setup()

    engine_id, selection = await selector.select_engine(
        project_id, JobRequirement(effort=Effort.STANDARD)
    )

    assert engine_id in {EngineId.CLAUDELOOP, EngineId.CODEXLOOP}
    assert selection.engine_id == engine_id


async def test_select_engine_rotates_between_engines() -> None:
    selector, project_id = await _setup()
    req = JobRequirement(effort=Effort.STANDARD)

    selected = set()
    for _ in range(10):
        eid, _ = await selector.select_engine(project_id, req)
        selected.add(eid)

    assert len(selected) == 2


async def test_select_engine_raises_when_no_eligible() -> None:
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    # Only create a record with circuit open
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP, circuit="open"))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))


async def test_select_engine_respects_excluded() -> None:
    selector, project_id = await _setup()

    engine_id, _ = await selector.select_engine(
        project_id,
        JobRequirement(effort=Effort.STANDARD, excluded=frozenset({EngineId.CLAUDELOOP})),
    )

    assert engine_id == EngineId.CODEXLOOP


async def test_select_engine_respects_allow_list() -> None:
    selector, project_id = await _setup(
        engines=[EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.GPTOSSLOOP]
    )

    engine_id, _ = await selector.select_engine(
        project_id,
        JobRequirement(effort=Effort.STANDARD),
        allow_list=frozenset({EngineId.CODEXLOOP}),
    )

    assert engine_id == EngineId.CODEXLOOP


async def test_select_engine_affinity_boosts_preferred_engine() -> None:
    selector, project_id = await _setup()

    # With affinity for codexloop, it should win more often
    codex_wins = 0
    for _ in range(20):
        eid, _ = await selector.select_engine(
            project_id,
            JobRequirement(effort=Effort.STANDARD),
            affinity_engine=EngineId.CODEXLOOP,
        )
        if eid == EngineId.CODEXLOOP:
            codex_wins += 1

    assert codex_wins > 10


async def test_select_engine_updates_cursors() -> None:
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    for eid in [EngineId.CLAUDELOOP, EngineId.CODEXLOOP]:
        await repo.upsert(_healthy_record(project_id, eid))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))

    # Cursors should now exist
    cursors = await cursor_repo.list_for_project(project_id)
    assert len(cursors) >= 2


async def test_select_engine_with_no_health_records_raises() -> None:
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(uuid4(), JobRequirement(effort=Effort.STANDARD))


async def test_select_engine_skips_uninstalled_engines() -> None:
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP, installed=False))
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    eid, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))
    assert eid == EngineId.CODEXLOOP


async def test_select_engine_skips_unknown_descriptors() -> None:
    """Health records for engines not in descriptors dict should be skipped."""
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors={
            EngineId.CODEXLOOP: ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CODEXLOOP]
        },
    )

    eid, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))
    assert eid == EngineId.CODEXLOOP


async def test_select_engine_handles_missing_cursor_gracefully() -> None:
    """When cursor_map is empty after init (edge case), fallback creates cursor."""
    repo = FakeEngineHealthRepository()
    project_id = uuid4()

    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))

    class _BrokenCursorRepo(FakeRotationCursorRepository):
        async def initialize_for_project(
            self, project_id: object, engines: tuple[EngineId, ...]
        ) -> tuple[RotationCursor, ...]:
            return ()

        async def list_for_project(self, project_id: object) -> tuple[RotationCursor, ...]:
            return ()

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=_BrokenCursorRepo(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    eid, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))
    assert eid == EngineId.CLAUDELOOP


async def test_select_engine_skips_auth_expired_engines() -> None:
    repo = FakeEngineHealthRepository()
    cursor_repo = FakeRotationCursorRepository()
    project_id = uuid4()

    # Auth expired (auth_ok_at is None)
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP, auth_ok_at=None))
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP))

    svc = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=svc,
        cursor_repository=cursor_repo,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    eid, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD))
    assert eid == EngineId.CODEXLOOP


async def test_an_expired_open_circuit_half_opens_and_probes() -> None:
    """The probe deadline must actually fire at selection: without it an
    opened circuit could only be closed by a success that could never
    happen, because open circuits are never selected -- one capacity
    rejection removed an engine from the project permanently, live."""
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    past = datetime.now(UTC) - timedelta(minutes=30)
    stuck_open = _replace(
        _healthy_record(project_id, EngineId.CLAUDELOOP),
        circuit="open",
        resets_at=past,
    )
    await repo.upsert(stuck_open)
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CLAUDELOOP


async def test_an_open_circuit_before_its_deadline_stays_excluded() -> None:
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    import pytest as _pytest

    from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    future = datetime.now(UTC) + timedelta(minutes=30)
    for resets_at in (future, None):
        stuck_open = _replace(
            _healthy_record(project_id, EngineId.CLAUDELOOP),
            circuit="open",
            resets_at=resets_at,
        )
        await repo.upsert(stuck_open)
        selector = EngineSelector(
            health_service=EngineHealthService(repo),
            cursor_repository=FakeRotationCursorRepository(),
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
        )
        with _pytest.raises(NoEligibleEngine):
            await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))


async def test_a_credit_exhausted_circuit_half_opens_once_its_probe_time_passes() -> None:
    """CreditsExhausted carries no resets_at -- it never will, a credits
    balance has no clock -- so its backoff lands in probe_next_at alone.
    Reading only resets_at left the engine excluded for the rest of the
    project until a human edited engine_health by hand."""
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    out_of_credits = _replace(
        _healthy_record(project_id, EngineId.CLAUDELOOP),
        circuit="open",
        capacity_state="CreditsExhausted",
        resets_at=None,
        probe_next_at=datetime.now(UTC) - timedelta(minutes=1),
        probe_attempt=1,
        consecutive_fail=1,
    )
    await repo.upsert(out_of_credits)
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CLAUDELOOP


async def test_a_credit_exhausted_circuit_before_its_probe_time_stays_excluded() -> None:
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    out_of_credits = _replace(
        _healthy_record(project_id, EngineId.CLAUDELOOP),
        circuit="open",
        capacity_state="CreditsExhausted",
        resets_at=None,
        probe_next_at=datetime.now(UTC) + timedelta(minutes=5),
    )
    await repo.upsert(out_of_credits)
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))


async def test_the_earliest_of_the_two_probe_times_decides() -> None:
    """A window deadline far in the future must not hold back a backoff
    probe that is already due, and vice versa."""
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(
        _replace(
            _healthy_record(project_id, EngineId.CLAUDELOOP),
            circuit="open",
            resets_at=now + timedelta(hours=1),
            probe_next_at=now - timedelta(minutes=1),
        )
    )
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CLAUDELOOP


async def test_an_authentication_opened_circuit_has_no_probe_time_and_stays_excluded() -> None:
    """Waiting cannot fix a credential, so AuthenticationFailed schedules
    neither time and the engine stays out -- visibly -- until a human
    re-authenticates and a preflight proves it."""
    from dataclasses import replace as _replace

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(
        _replace(
            _healthy_record(project_id, EngineId.CLAUDELOOP),
            circuit="open",
            capacity_state="AuthenticationFailed",
            resets_at=None,
            probe_next_at=None,
        )
    )
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))


async def test_a_recorded_credit_exhaustion_is_probed_again_without_a_hand_edit() -> None:
    """End to end over the real service: record the rejection, let the
    scheduled probe time arrive, and the engine comes back by itself."""
    from dataclasses import replace as _replace
    from datetime import UTC, datetime, timedelta

    from vibey.domain.engine.models.credits_exhausted import CreditsExhausted

    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    service = EngineHealthService(repo)
    selector = EngineSelector(
        health_service=service,
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    rejected = await service.record_capacity_rejection(
        project_id, EngineId.CLAUDELOOP, CreditsExhausted()
    )
    assert rejected.resets_at is None
    assert rejected.probe_next_at is not None
    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    # The clock reaches the scheduled probe. Nothing else changes.
    await repo.upsert(_replace(rejected, probe_next_at=datetime.now(UTC) - timedelta(seconds=1)))

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CLAUDELOOP


def test_the_selector_satisfies_its_declared_seam() -> None:
    """ADR-0016: `interfaces/engines.py::EngineSelectorInterface` is the contract.

    An interface nothing checks is a comment. This is the check.
    """
    selector = EngineSelector(
        health_service=EngineHealthService(FakeEngineHealthRepository()),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    assert isinstance(selector, EngineSelectorInterface)


# ── tiers: sovereign before paid (sub-doctrine 8.a, ADR-0038) ────────────────


async def test_a_healthy_paid_engine_is_preferred_over_every_local_one() -> None:
    selector, project_id = await _setup(
        engines=[EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.QWENLOOP]
    )

    for _ in range(6):
        engine_id, selection = await selector.select_engine(
            project_id, JobRequirement(effort=Effort.STANDARD)
        )
        assert engine_id in (EngineId.CLAUDELOOP, EngineId.CODEXLOOP)
        # SWRR ran over the paid tier alone: no local engine was a candidate.
        assert {c.engine_id for c in selection.candidates} == {
            EngineId.CLAUDELOOP,
            EngineId.CODEXLOOP,
        }


async def test_claudeloop_local_is_paid_side_and_never_shares_the_sovereign_tier() -> None:
    selector, project_id = await _setup(
        engines=[EngineId.CLAUDELOOP, EngineId.QWENLOOP, EngineId.CLAUDELOOP_LOCAL]
    )

    picked = [
        (await selector.select_engine(project_id, JobRequirement(effort=Effort.STANDARD)))[0]
        for _ in range(4)
    ]

    assert set(picked) == {EngineId.CLAUDELOOP, EngineId.CLAUDELOOP_LOCAL}


async def test_paid_engines_are_the_fallback_when_no_local_engine_is_eligible() -> None:
    selector, project_id = await _setup(engines=[EngineId.CLAUDELOOP, EngineId.CODEXLOOP])
    mixed_selector, local_project = await _setup(engines=[EngineId.CLAUDELOOP, EngineId.QWENLOOP])

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))
    assert engine_id in {EngineId.CLAUDELOOP, EngineId.CODEXLOOP}

    # The local engine excluded (a wind-down away from it, or a verify of its work).
    engine_id, _ = await mixed_selector.select_engine(
        local_project,
        JobRequirement(effort=Effort.LOW, excluded=frozenset({EngineId.QWENLOOP})),
    )
    assert engine_id is EngineId.CLAUDELOOP


async def test_an_open_local_circuit_hands_the_job_to_a_paid_engine() -> None:
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CLAUDELOOP))
    await repo.upsert(
        _healthy_record(
            project_id,
            EngineId.CLAUDELOOP_LOCAL,
            circuit="open",
            capacity_state="AuthenticationFailed",
        )
    )
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CLAUDELOOP


async def test_a_local_tier_decayed_to_zero_weight_does_not_strand_the_job() -> None:
    """Preference is decided by who can win a round, not by who is present: a local
    engine whose failure average has reached 1.0 carries no weight, and a healthy paid
    engine takes the job instead of `select` refusing the whole round."""
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    await repo.upsert(_healthy_record(project_id, EngineId.CODEXLOOP))
    await repo.upsert(_healthy_record(project_id, EngineId.QWENLOOP, ewma_failure=1.0))
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )

    engine_id, _ = await selector.select_engine(project_id, JobRequirement(effort=Effort.LOW))

    assert engine_id is EngineId.CODEXLOOP


async def _why_none_fits(
    records: list[EngineHealthRecord],
    project_id: object,
    *,
    requirement: JobRequirement | None = None,
    allow_list: frozenset[EngineId] | None = None,
) -> str:
    repo = FakeEngineHealthRepository()
    for record in records:
        await repo.upsert(record)
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
    )
    with pytest.raises(NoEligibleEngine) as caught:
        await selector.select_engine(
            project_id, requirement or JobRequirement(effort=Effort.LOW), allow_list=allow_list
        )
    return str(caught.value)


async def test_a_job_nothing_can_take_says_why_each_engine_was_turned_down() -> None:
    project = uuid4()
    stale = datetime(2020, 1, 1, tzinfo=UTC)

    message = await _why_none_fits(
        [
            _healthy_record(project, EngineId.GPTOSSLOOP, conformance_ok=False),
            _healthy_record(project, EngineId.CLAUDELOOP, installed=False, auth_ok_at=stale),
            _healthy_record(project, EngineId.CODEXLOOP, circuit="open"),
        ],
        project,
        requirement=JobRequirement(effort=Effort.LOW, excluded=frozenset({EngineId.GPTOSSLOOP})),
        allow_list=frozenset({EngineId.GPTOSSLOOP, EngineId.CLAUDELOOP}),
    )

    assert message.startswith(f"No engines meet requirements for project {project} (")
    assert (
        "gptossloop: not conformant (run `vibey doctor --conformance`), excluded for this attempt"
        in message
    )
    assert "claudeloop: not installed, its login check is stale or failed" in message
    assert "codexloop: its circuit is open, not in this worker's --engines" in message


async def test_an_engine_this_worker_may_use_but_has_no_health_record_for_is_named() -> None:
    project = uuid4()

    message = await _why_none_fits(
        [_healthy_record(project, EngineId.CODEXLOOP)],
        project,
        allow_list=frozenset({EngineId.GPTOSSLOOP}),
    )

    assert "codexloop: not in this worker's --engines" in message
    assert "gptossloop: no health record for this project yet" in message


async def test_a_project_with_no_health_records_at_all_says_so() -> None:
    message = await _why_none_fits([], uuid4())

    assert message.endswith("(no engine has a health record)")


async def test_a_circuit_state_this_vibey_cannot_read_is_named_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = uuid4()
    monkeypatch.setattr(EngineSelector, "_circuit_state", lambda self, record, *, now: None)

    message = await _why_none_fits([_healthy_record(project, EngineId.CLAUDELOOP)], project)

    assert "claudeloop: its circuit state could not be read" in message
    assert "no health record" not in message


def test_an_engine_that_lacks_a_capability_the_job_needs_is_said_to() -> None:
    from vibey.domain.engine.models.available import Available
    from vibey.domain.engine.models.capability import Capability
    from vibey.domain.engine.models.circuit_state import CircuitState
    from vibey.domain.engine.models.engine_runtime import EngineRuntime
    from vibey.domain.engine.services.circuit import Circuit
    from vibey.domain.engine.services.rotation import Rotation

    descriptor = ClaudeloopLocalDescriptors.by_engine_id()[EngineId.GPTOSSLOOP]
    runtime = EngineRuntime(
        engine_id=EngineId.GPTOSSLOOP,
        descriptor=descriptor,
        circuit=Circuit(
            state=CircuitState.CLOSED,
            capacity=Available(),
            probe=None,
            consecutive_failures=0,
            ewma_failure=0.0,
        ),
        installed=True,
        conformance_ok=True,
        auth_valid=True,
    )
    needs = JobRequirement(
        effort=Effort.LOW, capabilities=frozenset(set(Capability) - set(descriptor.capabilities))
    )

    assert Rotation.rejections([runtime], requirement=needs) == (
        "gptossloop: lacks a capability the job needs",
    )
    assert Rotation.rejections([runtime], requirement=JobRequirement(effort=Effort.LOW)) == ()


async def _weighted_setup(
    factors: dict[EngineId, float], other: EngineId = EngineId.CODEXLOOP
) -> tuple[EngineSelector, UUID, FixedEvidenceWeights]:
    """Claude and `other` with equal base weights; `other` keeps its own tier."""
    known = ClaudeloopLocalDescriptors.by_engine_id()
    claude = replace(known[EngineId.CLAUDELOOP], base_weight=1)
    rival = replace(claude, engine_id=other, tier=known[other].tier)
    repo = FakeEngineHealthRepository()
    project_id = uuid4()
    for engine in (EngineId.CLAUDELOOP, other):
        await repo.upsert(_healthy_record(project_id, engine))
    evidence = FixedEvidenceWeights(factors)
    selector = EngineSelector(
        health_service=EngineHealthService(repo),
        cursor_repository=FakeRotationCursorRepository(),
        descriptors={EngineId.CLAUDELOOP: claude, other: rival},
        evidence=evidence,
    )
    return selector, project_id, evidence


async def _picks(selector: EngineSelector, project_id: UUID, count: int) -> list[EngineId]:
    requirement = JobRequirement(effort=Effort.HIGH)
    return [(await selector.select_engine(project_id, requirement))[0] for _ in range(count)]


async def test_evidence_factors_shift_the_round_robin() -> None:
    selector, project_id, _ = await _weighted_setup(
        {EngineId.CLAUDELOOP: 1.5, EngineId.CODEXLOOP: 0.5}
    )

    assert await _picks(selector, project_id, 4) == [
        EngineId.CLAUDELOOP,
        EngineId.CODEXLOOP,
        EngineId.CLAUDELOOP,
        EngineId.CLAUDELOOP,
    ]


async def test_evidence_never_overrides_the_tier_order() -> None:
    selector, project_id, _ = await _weighted_setup(
        {EngineId.CLAUDELOOP: 0.5, EngineId.GPTOSSLOOP: 1.5}, other=EngineId.GPTOSSLOOP
    )

    assert await _picks(selector, project_id, 3) == [EngineId.CLAUDELOOP] * 3


async def test_factors_are_read_once_per_selection() -> None:
    selector, project_id, evidence = await _weighted_setup({})

    await _picks(selector, project_id, 2)

    assert [asked for asked, _ in evidence.asked] == [project_id, project_id]
    assert set(evidence.asked[0][1]) == {EngineId.CLAUDELOOP, EngineId.CODEXLOOP}


async def test_only_eligible_engines_are_asked_about_and_none_when_nothing_fits() -> None:
    selector, project_id, evidence = await _weighted_setup({})
    excluded = frozenset({EngineId.CODEXLOOP})

    await selector.select_engine(project_id, JobRequirement(effort=Effort.HIGH, excluded=excluded))
    with pytest.raises(NoEligibleEngine):
        await selector.select_engine(
            project_id,
            JobRequirement(effort=Effort.HIGH, excluded=excluded | {EngineId.CLAUDELOOP}),
        )

    assert evidence.asked == [(project_id, (EngineId.CLAUDELOOP,))]
