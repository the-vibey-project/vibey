# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two public halves of BUILD selection (ADR-0046 §2): `weighted_candidates` names why
every other pool engine is not a candidate, and `select_from` picks."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.engines import FakeEngineHealthRepository, FakeRotationCursorRepository
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.engine_selector_interface import (
    EngineSelectorInterface,
)
from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.exclusion_reason import ExclusionReason
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)

STANDARD = JobRequirement(effort=Effort.STANDARD)
CLAUDE = EngineId.CLAUDELOOP
CODEX = EngineId.CODEXLOOP
SOVEREIGN = EngineId.GPTOSSLOOP


def _record(project_id: UUID, engine_id: EngineId, **overrides: object) -> EngineHealthRecord:
    now = datetime.now(UTC)
    values: dict[str, object] = {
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
    values.update(overrides)
    return EngineHealthRecord(**values)  # type: ignore[arg-type]


def _build(
    records: tuple[EngineHealthRecord, ...] = (),
    *,
    descriptors: dict | None = None,
) -> tuple[EngineSelector, FakeRotationCursorRepository]:
    cursors = FakeRotationCursorRepository()
    selector = EngineSelector(
        health_service=EngineHealthService(FakeEngineHealthRepository(records)),
        cursor_repository=cursors,
        descriptors=ClaudeloopLocalDescriptors.by_engine_id()
        if descriptors is None
        else descriptors,
    )
    return selector, cursors


async def test_weighted_candidates_carry_every_eligible_engine_with_its_weight() -> None:
    project = uuid4()
    selector, _ = _build((_record(project, CLAUDE), _record(project, CODEX)))

    weighted = await selector.weighted_candidates(project, STANDARD)

    assert weighted.project_id == project
    assert {c.engine_id for c in weighted.candidates} == {CLAUDE, CODEX}
    descriptors = ClaudeloopLocalDescriptors.by_engine_id()
    assert {c.engine_id: c.effective_weight for c in weighted.candidates} == {
        engine: descriptors[engine].base_weight for engine in (CLAUDE, CODEX)
    }
    assert weighted.exclusions == ()


async def test_nothing_eligible_returns_no_candidates_and_leaves_the_cursors_alone() -> None:
    project = uuid4()
    selector, cursors = _build()

    weighted = await selector.weighted_candidates(project, STANDARD, allow_list=frozenset({CLAUDE}))

    assert weighted.candidates == ()
    assert weighted.exclusions == (AdapterExclusion("claudeloop", ExclusionReason.NO_HEALTH_ROW),)
    assert await cursors.list_for_project(project) == ()


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        (
            {"installed": False, "conformance_ok": False},
            AdapterExclusion("claudeloop", ExclusionReason.NOT_INSTALLED),
        ),
        (
            {"conformance_ok": False, "auth_ok_at": None},
            AdapterExclusion("claudeloop", ExclusionReason.CONFORMANCE_FAILED),
        ),
        (
            {"auth_ok_at": None},
            AdapterExclusion("claudeloop", ExclusionReason.AUTHENTICATION_STALE),
        ),
        (
            {"auth_ok_at": datetime.now(UTC) - timedelta(hours=25)},
            AdapterExclusion("claudeloop", ExclusionReason.AUTHENTICATION_STALE),
        ),
        (
            {"circuit": "open", "capacity_state": "CreditsExhausted"},
            AdapterExclusion(
                "claudeloop", ExclusionReason.CIRCUIT_OPEN, capacity_state="CreditsExhausted"
            ),
        ),
        (
            {"circuit": "tripped"},
            AdapterExclusion(
                "claudeloop",
                ExclusionReason.CIRCUIT_OPEN,
                detail="unrecognized circuit state tripped",
            ),
        ),
    ],
)
async def test_each_ineligible_engine_names_the_first_rule_it_fails(
    overrides: dict[str, object], expected: AdapterExclusion
) -> None:
    project = uuid4()
    # Seeded through the constructor: a circuit state a newer vibey wrote is read, never written.
    selector, _ = _build((_record(project, CLAUDE, **overrides),))

    weighted = await selector.weighted_candidates(project, STANDARD)

    assert weighted.candidates == ()
    assert weighted.exclusions == (expected,)


async def test_a_job_exclusion_and_a_missing_capability_are_named() -> None:
    project = uuid4()
    selector, _ = _build((_record(project, CLAUDE),))

    excluded = await selector.weighted_candidates(
        project, JobRequirement(effort=Effort.STANDARD, excluded=frozenset({CLAUDE}))
    )
    missing = await selector.weighted_candidates(
        project,
        JobRequirement(effort=Effort.STANDARD, capabilities=frozenset({Capability.WEB_SEARCH})),
    )

    assert excluded.exclusions == (AdapterExclusion("claudeloop", ExclusionReason.EXCLUDED_BY_JOB),)
    assert missing.exclusions == (
        AdapterExclusion(
            "claudeloop", ExclusionReason.MISSING_CAPABILITY, detail="missing web_search"
        ),
    )


async def test_a_half_open_circuit_is_a_candidate_not_an_exclusion() -> None:
    project = uuid4()
    probe_due = datetime.now(UTC) - timedelta(minutes=1)
    selector, _ = _build((_record(project, CLAUDE, circuit="open", probe_next_at=probe_due),))

    weighted = await selector.weighted_candidates(project, STANDARD)

    assert [c.health_factor for c in weighted.candidates] == [0.25]
    assert all(c.effective_weight > 0 for c in weighted.candidates)
    assert weighted.exclusions == ()


async def test_rows_outside_the_pool_are_not_reported() -> None:
    project = uuid4()
    selector, _ = _build((_record(project, CLAUDE), _record(project, CODEX, installed=False)))

    weighted = await selector.weighted_candidates(project, STANDARD, allow_list=frozenset({CLAUDE}))

    assert weighted.exclusions == ()


async def test_engines_without_a_descriptor_are_not_reported() -> None:
    project = uuid4()
    descriptors = {CLAUDE: ClaudeloopLocalDescriptors.by_engine_id()[CLAUDE]}
    selector, _ = _build(
        (_record(project, CLAUDE), _record(project, CODEX, installed=False)),
        descriptors=descriptors,
    )

    weighted = await selector.weighted_candidates(
        project, STANDARD, allow_list=frozenset({CLAUDE, CODEX})
    )

    assert weighted.exclusions == ()


async def test_exclusions_are_sorted_by_engine_id() -> None:
    project = uuid4()
    selector, _ = _build(
        (_record(project, CLAUDE, auth_ok_at=None), _record(project, CODEX, installed=False))
    )

    weighted = await selector.weighted_candidates(
        project, STANDARD, allow_list=frozenset({SOVEREIGN, CODEX, CLAUDE})
    )

    assert [e.engine_id for e in weighted.exclusions] == ["claudeloop", "codexloop", "gptossloop"]


async def test_affinity_reaches_the_candidate() -> None:
    project = uuid4()
    selector, _ = _build((_record(project, CLAUDE), _record(project, CODEX)))

    weighted = await selector.weighted_candidates(project, STANDARD, affinity_engine=CLAUDE)

    base = {e: d.base_weight for e, d in ClaudeloopLocalDescriptors.by_engine_id().items()}
    weights = {c.engine_id: (c.affinity_factor, c.effective_weight) for c in weighted.candidates}
    assert weights == {CLAUDE: (2.0, 2 * base[CLAUDE]), CODEX: (1.0, base[CODEX])}


async def test_select_from_nothing_raises_todays_message() -> None:
    project = uuid4()
    selector, _ = _build()

    with pytest.raises(NoEligibleEngine) as raised:
        await selector.select_from(WeightedCandidates(project, (), ()))

    assert str(raised.value) == (
        f"No engines meet requirements for project {project} (no engine has a health record)"
    )


async def test_select_from_prefers_the_sovereign_tier_and_saves_the_cursors() -> None:
    project = uuid4()
    selector, cursors = _build((_record(project, CLAUDE), _record(project, SOVEREIGN)))

    engine_id, selection = await selector.select_from(
        await selector.weighted_candidates(project, STANDARD)
    )

    assert engine_id is SOVEREIGN
    assert selection.engine_id is SOVEREIGN
    assert await cursors.get(project, SOVEREIGN) is not None


async def test_select_engine_equals_select_from_over_weighted_candidates() -> None:
    project = uuid4()
    records = (_record(project, CLAUDE), _record(project, CODEX))
    whole, _ = _build(records)
    halves, _ = _build(records)

    direct = [(await whole.select_engine(project, STANDARD))[0] for _ in range(6)]
    split = [
        (await halves.select_from(await halves.weighted_candidates(project, STANDARD)))[0]
        for _ in range(6)
    ]

    assert direct == split


async def test_the_selector_still_satisfies_its_interface() -> None:
    selector, _ = _build()

    assert isinstance(selector, EngineSelectorInterface)
    assert hasattr(EngineSelectorInterface, "weighted_candidates")
    assert hasattr(EngineSelectorInterface, "select_from")
