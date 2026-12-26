# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fit gates; attention ranks (#841)."""

import random

import pytest

from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind
from vibey.domain.explorer.models.candidate import Candidate
from vibey.domain.explorer.models.candidate_features import CandidateFeatures
from vibey.domain.explorer.models.fit_assessment import FitAssessment
from vibey.domain.explorer.models.gate_verdict import GateVerdict
from vibey.domain.explorer.services.capability_scorer import CapabilityScorer
from vibey.domain.explorer.services.interfaces.capability_scorer_interface import (
    CapabilityScorerInterface,
)

FIT = (
    "language_supported",
    "has_tests",
    "layered",
    "interface_shaped",
    "reproducible_locally",
    "dependencies_installable",
)
GATES = (*FIT, "bounded", "verifiable")


def _features(failing: set[str], attention: float = 1.0) -> CandidateFeatures:
    fit = FitAssessment(**{name: name not in failing for name in FIT})
    return CandidateFeatures(fit, "bounded" not in failing, "verifiable" not in failing, attention)


def _candidate(number: int) -> Candidate:
    url = f"https://example.org/o/r/issues/{number}"
    return Candidate(url, IntakeSourceKind.FORGE_ISSUE, "t", "a")


def test_the_gate_names_every_failed_criterion() -> None:
    scorer = CapabilityScorer()

    assert scorer.gate(_features(set(GATES))) == GateVerdict(False, GATES)
    assert scorer.gate(_features({"verifiable", "has_tests"})) == GateVerdict(
        False, ("has_tests", "verifiable")
    )
    assert scorer.gate(_features(set())) == GateVerdict(True, ())


def test_popularity_never_rescues_a_failed_fit() -> None:
    rng = random.Random(841)
    for _ in range(200):
        failing = set(rng.sample(GATES, rng.randint(1, len(GATES))))
        scored = [(_candidate(1), _features(failing, 1e12)), (_candidate(2), _features(set(), 0.0))]

        assert CapabilityScorer().rank(scored) == [_candidate(2)]


def test_attention_only_orders_the_passing() -> None:
    rng = random.Random(841)
    for _ in range(200):
        scored = []
        for number in rng.sample(range(100), rng.randint(0, 8)):
            failing = set(rng.sample(GATES, rng.choice((0, 0, 1))))
            scored.append((_candidate(number), _features(failing, float(rng.randint(0, 3)))))
        passing = [(c, f) for c, f in scored if CapabilityScorer().gate(f).passed]
        expected = sorted(passing, key=lambda pair: (-pair[1].attention, pair[0].source_url))

        assert CapabilityScorer().rank(scored) == [c for c, _ in expected]


def test_a_quiet_day_ranks_nothing() -> None:
    assert CapabilityScorer().rank([]) == []
    assert CapabilityScorer().rank([(_candidate(1), _features({"bounded"}))]) == []


@pytest.mark.parametrize("attention", [-1.0, float("nan"), float("inf")])
def test_attention_must_be_finite_and_non_negative(attention: float) -> None:
    with pytest.raises(ValueError) as refused:
        _features(set(), attention)

    assert str(refused.value) == "attention must be a finite, non-negative number"


def test_the_scorer_satisfies_its_interface() -> None:
    assert isinstance(CapabilityScorer(), CapabilityScorerInterface)
