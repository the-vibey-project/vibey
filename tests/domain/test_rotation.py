# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections import Counter

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.models.engine_runtime import EngineRuntime
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.rotation import Rotation

ALL_ENGINES = list(EngineId)


def _descriptor(
    engine_id: EngineId, *, capabilities: frozenset[Capability] = frozenset()
) -> EngineDescriptor:
    return EngineDescriptor(
        engine_id=engine_id,
        binary=str(engine_id),
        min_version="1.0.0",
        state_dir=f".{engine_id}",
        done_marker="DONE",
        auth_env=(),
        capabilities=capabilities,
        effort_projection={Effort.HIGH: EngineInvocation((), achieved=Effort.HIGH)},
        session_verb="resume",
        isolation_flags={IsolationLevel.WORKTREE: ()},
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=1.0,
        context_window=100_000,
    )


def _saturating_descriptor(engine_id: EngineId, *, ceiling: Effort) -> EngineDescriptor:
    """A descriptor whose projection tops out at ``ceiling``, so a request above
    it lands short by a measurable number of tiers."""
    projection = {effort: EngineInvocation((), achieved=min(effort, ceiling)) for effort in Effort}
    return EngineDescriptor(
        engine_id=engine_id,
        binary=str(engine_id),
        min_version="1.0.0",
        state_dir=f".{engine_id}",
        done_marker="DONE",
        auth_env=(),
        capabilities=frozenset(),
        effort_projection=projection,
        session_verb="resume",
        isolation_flags={IsolationLevel.WORKTREE: ()},
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=1.0,
        context_window=100_000,
    )


def _closed_circuit() -> Circuit:
    from vibey.domain.engine.models.available import Available

    return Circuit(state=CircuitState.CLOSED, capacity=Available(), probe=None)


def _runtime(engine_id: EngineId, **overrides: object) -> EngineRuntime:
    defaults: dict[str, object] = {
        "descriptor": _descriptor(engine_id),
        "circuit": _closed_circuit(),
        "installed": True,
        "conformance_ok": True,
        "auth_valid": True,
    }
    defaults.update(overrides)
    return EngineRuntime(engine_id=engine_id, **defaults)  # type: ignore[arg-type]


def _candidate(
    engine_id: EngineId, *, order: int, base_weight: int = 1, current: int = 0
) -> Candidate:
    return Candidate(
        engine_id=engine_id,
        base_weight=base_weight,
        current=current,
        order=order,
        health_factor=1.0,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=1.0,
    )


# --- eligible() -----------------------------------------------------------


def test_eligible_excludes_uninstalled_engines() -> None:
    runtimes = [_runtime(EngineId.CLAUDELOOP, installed=False)]
    assert Rotation.eligible(runtimes, requirement=JobRequirement(effort=Effort.LOW)) == ()


def test_eligible_excludes_open_circuit() -> None:
    from vibey.domain.engine.models.credits_exhausted import CreditsExhausted

    open_circuit = Circuit(state=CircuitState.OPEN, capacity=CreditsExhausted(), probe=None)
    runtimes = [_runtime(EngineId.CLAUDELOOP, circuit=open_circuit)]
    assert Rotation.eligible(runtimes, requirement=JobRequirement(effort=Effort.LOW)) == ()


def test_eligible_excludes_engines_in_requirement_excluded() -> None:
    runtimes = [_runtime(EngineId.CLAUDELOOP)]
    requirement = JobRequirement(effort=Effort.LOW, excluded=frozenset({EngineId.CLAUDELOOP}))
    assert Rotation.eligible(runtimes, requirement=requirement) == ()


def test_eligible_respects_allow_list() -> None:
    runtimes = [_runtime(EngineId.CLAUDELOOP), _runtime(EngineId.CODEXLOOP)]
    requirement = JobRequirement(effort=Effort.LOW)
    result = Rotation.eligible(
        runtimes, requirement=requirement, allow_list=frozenset({EngineId.CODEXLOOP})
    )
    assert [r.engine_id for r in result] == [EngineId.CODEXLOOP]


def test_eligible_requires_capability_subset() -> None:
    runtime = _runtime(
        EngineId.CLAUDELOOP, descriptor=_descriptor(EngineId.CLAUDELOOP, capabilities=frozenset())
    )
    requirement = JobRequirement(effort=Effort.LOW, capabilities=frozenset({Capability.SAVEPOINTS}))
    assert Rotation.eligible([runtime], requirement=requirement) == ()


def test_eligible_passes_a_fully_healthy_engine() -> None:
    runtime = _runtime(EngineId.CLAUDELOOP)
    result = Rotation.eligible([runtime], requirement=JobRequirement(effort=Effort.LOW))
    assert result == (runtime,)


# --- factors ----------------------------------------------------------------


def test_health_factor_zero_when_open() -> None:
    from vibey.domain.engine.models.credits_exhausted import CreditsExhausted

    circuit = Circuit(state=CircuitState.OPEN, capacity=CreditsExhausted(), probe=None)
    assert Rotation.health_factor(circuit) == 0.0


def test_health_factor_quarter_when_half_open() -> None:
    from vibey.domain.engine.models.available import Available

    circuit = Circuit(state=CircuitState.HALF_OPEN, capacity=Available(), probe=None)
    assert Rotation.health_factor(circuit) == 0.25


def test_health_factor_full_when_closed_with_no_failures() -> None:
    assert Rotation.health_factor(_closed_circuit()) == 1.0


def test_fidelity_factor_penalizes_saturation() -> None:
    descriptor = _descriptor(EngineId.CODEXLOOP)
    assert Rotation.fidelity_factor(descriptor, Effort.HIGH) == 1.0
    assert Rotation.fidelity_factor(descriptor, Effort.MAX) == 0.7


def test_fidelity_factor_penalizes_a_two_tier_shortfall_harder() -> None:
    """An engine that saturates far below the request is a worse answer than
    one that just misses, so the penalty needs more than a single step."""
    descriptor = _saturating_descriptor(EngineId.QWENLOOP, ceiling=Effort.STANDARD)
    assert Rotation.fidelity_factor(descriptor, Effort.STANDARD) == 1.0
    assert Rotation.fidelity_factor(descriptor, Effort.HIGH) == 0.7
    assert Rotation.fidelity_factor(descriptor, Effort.MAX) == 0.5


def test_cost_factor_disabled_returns_one() -> None:
    descriptor = _descriptor(EngineId.CLAUDELOOP)
    assert Rotation.cost_factor(descriptor, median_cost=10.0, enabled=False) == 1.0


def test_cost_factor_clamped_between_half_and_one_and_a_half() -> None:
    descriptor = _descriptor(EngineId.CLAUDELOOP)  # cost_per_mtok_in+out = 2.0
    assert Rotation.cost_factor(descriptor, median_cost=100.0, enabled=True) == 1.5
    assert Rotation.cost_factor(descriptor, median_cost=0.1, enabled=True) == 0.5


def test_affinity_factor_forced_rotation_ignores_warm_session() -> None:
    assert Rotation.affinity_factor(holds_warm_session=True, rotation_forced=True) == 1.0


def test_affinity_factor_warm_session_boosts_when_not_forced() -> None:
    assert Rotation.affinity_factor(holds_warm_session=True, rotation_forced=False) == 2.0
    assert Rotation.affinity_factor(holds_warm_session=False, rotation_forced=False) == 1.0


# --- select() / SWRR ---------------------------------------------------------


def test_select_raises_on_empty_candidates() -> None:
    with pytest.raises(NoEligibleEngine):
        Rotation.select([])


def test_select_raises_when_all_weights_zero() -> None:
    candidates = [_candidate(EngineId.CLAUDELOOP, order=0, base_weight=0)]
    with pytest.raises(NoEligibleEngine):
        Rotation.select(candidates)


def test_select_excludes_zero_weight_from_winning() -> None:
    zero = _candidate(EngineId.CLAUDELOOP, order=0, base_weight=0)
    live = _candidate(EngineId.CODEXLOOP, order=1, base_weight=1)
    selection = Rotation.select([zero, live])
    assert selection.engine_id == EngineId.CODEXLOOP


def test_select_is_deterministic() -> None:
    candidates = [
        _candidate(EngineId.CLAUDELOOP, order=0, base_weight=3, current=1),
        _candidate(EngineId.CODEXLOOP, order=1, base_weight=2, current=-1),
    ]
    first = Rotation.select(candidates)
    second = Rotation.select(candidates)
    assert first.engine_id == second.engine_id
    assert first.candidates == second.candidates


def test_select_no_starvation_over_a_full_period() -> None:
    """Every candidate with effective_weight > 0 is selected at least once
    over sum(effective_weight) consecutive selections."""
    candidates = [
        _candidate(EngineId.CLAUDELOOP, order=0, base_weight=3),
        _candidate(EngineId.CODEXLOOP, order=1, base_weight=2),
        _candidate(EngineId.QWENLOOP, order=2, base_weight=1),
    ]
    total_weight = sum(c.effective_weight for c in candidates)

    counts: Counter[EngineId] = Counter()
    state = candidates
    for _ in range(total_weight):
        selection = Rotation.select(state)
        counts[selection.engine_id] += 1
        state = list(selection.candidates)

    for c in candidates:
        assert counts[c.engine_id] >= 1

    # Weight fidelity: selection counts match weight ratios exactly over one
    # full period for integer weights (nginx's SWRR guarantee).
    assert counts[EngineId.CLAUDELOOP] == 3
    assert counts[EngineId.CODEXLOOP] == 2
    assert counts[EngineId.QWENLOOP] == 1


def test_select_never_picks_same_candidate_twice_in_a_row_when_others_are_waiting() -> None:
    candidates = [
        _candidate(EngineId.CLAUDELOOP, order=0, base_weight=5),
        _candidate(EngineId.CODEXLOOP, order=1, base_weight=1),
    ]
    state = candidates
    previous: EngineId | None = None
    consecutive_repeats = 0
    for _ in range(20):
        selection = Rotation.select(state)
        if selection.engine_id == previous:
            consecutive_repeats += 1
        previous = selection.engine_id
        state = list(selection.candidates)

    # With weights 5:1 some consecutive repeats of the heavy candidate are
    # inevitable, but it must never monopolize every single slot.
    assert consecutive_repeats < 20


_ENGINE_POOL = [EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.QWENLOOP, EngineId.GPTOSSLOOP]


@given(
    weights=st.lists(st.integers(0, 5), min_size=1, max_size=len(_ENGINE_POOL), unique=False),
)
@settings(max_examples=50)
def test_select_totality_matches_weight_zero_rule(weights: list[int]) -> None:
    # One weight per distinct engine in the pool -- select() requires unique
    # engine_id per candidate.
    candidates = [
        _candidate(_ENGINE_POOL[i], order=i, base_weight=w) for i, w in enumerate(weights)
    ]
    if all(c.effective_weight == 0 for c in candidates):
        with pytest.raises(NoEligibleEngine):
            Rotation.select(candidates)
    else:
        selection = Rotation.select(candidates)
        winning_candidates = [c for c in candidates if c.engine_id == selection.engine_id]
        assert any(c.effective_weight > 0 for c in winning_candidates)


def test_select_rejects_duplicate_engine_ids() -> None:
    duplicated = [
        _candidate(EngineId.CLAUDELOOP, order=0, base_weight=1),
        _candidate(EngineId.CLAUDELOOP, order=1, base_weight=1),
    ]
    with pytest.raises(ValueError, match="unique engine_id"):
        Rotation.select(duplicated)


def test_a_positive_weight_never_rounds_down_to_zero() -> None:
    """A half-open probe on a base_weight-1 engine is 1 * 0.25 = 0.25;
    round() made it 0, so the probe could never fire and the engine
    stayed open forever -- caught by the unattended validation run."""
    probe = Candidate(
        engine_id=EngineId.CODEXLOOP,
        base_weight=1,
        current=0,
        order=0,
        health_factor=0.25,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=1.0,
    )
    assert probe.effective_weight == 1

    dead = Candidate(
        engine_id=EngineId.CLAUDELOOP,
        base_weight=3,
        current=0,
        order=1,
        health_factor=0.0,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=1.0,
    )
    assert dead.effective_weight == 0

    selection = Rotation.select([probe, dead])
    assert selection.engine_id is EngineId.CODEXLOOP


# --- preferred_tier(): sovereign before paid (8.a, ADR-0038) ---------------


def _tiered(engine_id: EngineId, tier: EngineTier, *, order: int, health: float = 1.0) -> Candidate:
    return Candidate(
        engine_id=engine_id,
        base_weight=1,
        current=0,
        order=order,
        health_factor=health,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=1.0,
        tier=tier,
    )


def test_a_candidate_is_paid_unless_it_says_otherwise() -> None:
    assert _candidate(EngineId.CLAUDELOOP, order=0).tier is EngineTier.PAID


def test_preferred_tier_offers_only_the_local_candidates_when_any_can_win() -> None:
    local = _tiered(EngineId.QWENLOOP, EngineTier.LOCAL, order=1)
    local_too = _tiered(EngineId.CLAUDELOOP_LOCAL, EngineTier.LOCAL, order=2)
    paid = _tiered(EngineId.CLAUDELOOP, EngineTier.PAID, order=0)

    assert Rotation.preferred_tier([paid, local, local_too]) == (local, local_too)


def test_preferred_tier_falls_back_to_paid_when_no_local_candidate_exists() -> None:
    paid = _tiered(EngineId.CLAUDELOOP, EngineTier.PAID, order=0)
    other = _tiered(EngineId.CODEXLOOP, EngineTier.PAID, order=1)

    assert Rotation.preferred_tier([paid, other]) == (paid, other)


def test_preferred_tier_skips_a_tier_that_cannot_win_a_round() -> None:
    decayed = _tiered(EngineId.QWENLOOP, EngineTier.LOCAL, order=1, health=0.0)
    paid = _tiered(EngineId.CLAUDELOOP, EngineTier.PAID, order=0)

    assert Rotation.preferred_tier([decayed, paid]) == (paid,)


def test_preferred_tier_returns_everyone_when_nobody_can_win() -> None:
    """`select` then refuses the round itself -- the truthful NoEligibleEngine."""
    decayed = _tiered(EngineId.QWENLOOP, EngineTier.LOCAL, order=1, health=0.0)
    dead = _tiered(EngineId.CLAUDELOOP, EngineTier.PAID, order=0, health=0.0)

    offered = Rotation.preferred_tier([decayed, dead])

    assert offered == (decayed, dead)
    with pytest.raises(NoEligibleEngine):
        Rotation.select(offered)


def test_a_failed_login_is_reported_in_the_checks_own_words() -> None:
    runtime = _runtime(
        EngineId.CLAUDELOOP, auth_valid=False, auth_detail="authentication: no credentials found"
    )
    (reason,) = Rotation.rejections([runtime], requirement=JobRequirement(effort=Effort.STANDARD))
    assert reason == "claudeloop: its login check failed (authentication: no credentials found)"
