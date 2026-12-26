# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The outer rotation layer (ADR-0046 §2): sovereignloop first, and what a paid choice names."""

from uuid import uuid4

import pytest

from vibey.application.engine.contracts.loop_decision import LoopDecision
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.services.interfaces.loop_selector_interface import (
    LoopSelectorInterface,
)
from vibey.application.engine.services.loop_selector import LoopSelector
from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.exclusion_reason import ExclusionReason
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.loop_membership import LoopMembership
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)

DESCRIPTORS = ClaudeloopLocalDescriptors.by_engine_id()
NO_MODEL = "no local model can carry this job"


def _candidate(
    engine_id: EngineId,
    *,
    order: int = 0,
    health: float = 1.0,
    affinity: float = 1.0,
) -> Candidate:
    return Candidate(
        engine_id=engine_id,
        base_weight=1,
        current=0,
        order=order,
        health_factor=health,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=affinity,
        tier=DESCRIPTORS[engine_id].tier,
    )


SOVEREIGN = _candidate(EngineId.GPTOSSLOOP)
WEIGHTLESS = _candidate(EngineId.GPTOSSLOOP, health=0.0)
CLAUDE = _candidate(EngineId.CLAUDELOOP, order=1)


def _weighted(
    *candidates: Candidate, exclusions: tuple[AdapterExclusion, ...] = ()
) -> WeightedCandidates:
    return WeightedCandidates(uuid4(), candidates, exclusions)


def _selector() -> LoopSelector:
    return LoopSelector(descriptors=DESCRIPTORS)


def test_the_fixtures_sit_in_the_tiers_the_tests_assume() -> None:
    assert (SOVEREIGN.tier, CLAUDE.tier) == (EngineTier.LOCAL, EngineTier.PAID)


def test_a_positive_weight_sovereign_candidate_wins() -> None:
    assert _selector().choose(_weighted(SOVEREIGN, CLAUDE)) == LoopDecision(
        Loop.SOVEREIGNLOOP, (SOVEREIGN,), ()
    )


def test_a_warm_paid_session_never_beats_a_sovereign_candidate() -> None:
    warm = _candidate(EngineId.CLAUDELOOP, order=1, affinity=2.0)

    decision = _selector().choose(_weighted(SOVEREIGN, warm))

    assert decision is not None and decision.loop_id is Loop.SOVEREIGNLOOP


def test_paidloop_is_chosen_when_every_sovereign_candidate_has_no_weight() -> None:
    assert _selector().choose(_weighted(WEIGHTLESS, CLAUDE)) == LoopDecision(
        Loop.PAIDLOOP,
        (CLAUDE,),
        (
            AdapterExclusion(
                "gptossloop",
                ExclusionReason.NO_WEIGHT,
                detail="eligible, but its effective weight is 0",
            ),
        ),
    )


def test_the_selectors_reasons_are_kept_for_sovereign_engines_only() -> None:
    paid = AdapterExclusion(
        "claudeloop", ExclusionReason.CIRCUIT_OPEN, capacity_state="CreditsExhausted"
    )
    local = AdapterExclusion("gptossloop", ExclusionReason.CONFORMANCE_FAILED)
    codex = _candidate(EngineId.CODEXLOOP)

    decision = _selector().choose(_weighted(codex, exclusions=(paid, local)))

    assert decision == LoopDecision(Loop.PAIDLOOP, (codex,), (local,))


def test_an_unroutable_sovereign_loop_is_skipped_and_named() -> None:
    weighted = _weighted(SOVEREIGN, CLAUDE)
    excluded = {Loop.SOVEREIGNLOOP: NO_MODEL}
    selector = _selector()

    decision = selector.choose(weighted, excluded=excluded)

    named = (AdapterExclusion("gptossloop", ExclusionReason.UNROUTABLE, detail=NO_MODEL),)
    assert decision == LoopDecision(Loop.PAIDLOOP, (CLAUDE,), named)
    assert selector.sovereign_exclusions(weighted, excluded=excluded) == named


def test_a_weightless_sovereign_candidate_is_named_once_even_when_unroutable() -> None:
    named = _selector().sovereign_exclusions(
        _weighted(WEIGHTLESS), excluded={Loop.SOVEREIGNLOOP: NO_MODEL}
    )

    assert [e.reason for e in named] == [ExclusionReason.NO_WEIGHT]


@pytest.mark.parametrize(
    ("candidates", "excluded"),
    [
        ((), None),
        ((WEIGHTLESS, _candidate(EngineId.CLAUDELOOP, order=1, health=0.0)), None),
        ((SOVEREIGN, CLAUDE), {Loop.SOVEREIGNLOOP: NO_MODEL, Loop.PAIDLOOP: "unroutable"}),
    ],
)
def test_no_loop_qualifies(
    candidates: tuple[Candidate, ...], excluded: dict[Loop, str] | None
) -> None:
    assert _selector().choose(_weighted(*candidates), excluded=excluded) is None


def test_the_chosen_loop_keeps_its_zero_weight_members_in_order() -> None:
    codex = _candidate(EngineId.CODEXLOOP, order=2, health=0.0)

    decision = _selector().choose(_weighted(CLAUDE, codex))

    assert decision is not None and decision.candidates == (CLAUDE, codex)


def test_membership_is_the_declared_seam() -> None:
    selector = LoopSelector(descriptors=DESCRIPTORS, membership=LoopMembership())

    weighted = _weighted(SOVEREIGN, CLAUDE)

    assert selector.choose(weighted) == _selector().choose(weighted)


def test_the_selector_satisfies_its_interface() -> None:
    assert isinstance(_selector(), LoopSelectorInterface)
