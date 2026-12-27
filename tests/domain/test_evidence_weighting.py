# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The measured-evidence factor (8.g, issue #706)."""

import pytest

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_evidence import EngineEvidence
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.evidence_band import EvidenceBand
from vibey.domain.engine.services.evidence_weighting import EvidenceWeighting
from vibey.domain.engine.services.interfaces.evidence_weighting_interface import (
    EvidenceWeightingInterface,
)
from vibey.domain.engine.services.publication_policy import PublicationPolicy

A, B = list(EngineId)[:2]


def _evidence(engine_id, successes=20, failures=0, latency=10.0):
    return EngineEvidence(engine_id, successes, failures, latency)


def test_no_comparison_means_no_change():
    unmeasured = EngineEvidence(B, 0, 0, None)
    assert EvidenceWeighting().factors([_evidence(A), unmeasured]) == {A: 1.0, B: 1.0}
    assert unmeasured.success_rate is None


def test_two_measured_engines_worked_example():
    factors = EvidenceWeighting().factors([_evidence(A, latency=10), _evidence(B, latency=20)])
    assert factors == {A: 1.2247, B: 0.866}
    assert list(factors) == [A, B]


def test_factors_are_clamped_to_the_band():
    factors = EvidenceWeighting().factors(
        [_evidence(A, latency=1), _evidence(B, successes=0, failures=20, latency=1000)]
    )
    assert factors == {A: 1.5, B: 0.5}


@pytest.mark.parametrize(("share", "expected"), [(1.0, (1.0, 1.0)), (0.0, (1.5, 0.75))])
def test_success_share_extremes(share, expected):
    weighting = EvidenceWeighting(EvidenceBand(success_share=share))
    factors = weighting.factors([_evidence(A, latency=10), _evidence(B, latency=20)])
    assert (factors[A], factors[B]) == expected


def test_engines_that_never_succeed_are_compared_on_latency_alone():
    factors = EvidenceWeighting().factors(
        [
            _evidence(A, successes=0, failures=20, latency=10),
            _evidence(B, successes=0, failures=20, latency=20),
        ]
    )
    assert factors == {A: 1.2247, B: 0.866}


def test_under_sampled_engine_keeps_one():
    third = list(EngineId)[2]
    factors = EvidenceWeighting().factors(
        [_evidence(A, latency=10), _evidence(B, latency=20), _evidence(third, successes=19)]
    )
    assert factors[third] == 1.0 and factors[A] != 1.0


@pytest.mark.parametrize(
    ("build", "field"),
    [
        (lambda: EvidenceBand(floor=0), "floor"),
        (lambda: EvidenceBand(floor=1.1), "floor"),
        (lambda: EvidenceBand(ceiling=0.9), "ceiling"),
        (lambda: EvidenceBand(min_samples=0), "min_samples"),
        (lambda: EvidenceBand(success_share=1.1), "success_share"),
        (lambda: EngineEvidence(A, -1, 0, None), "successes"),
        (lambda: EngineEvidence(A, 0, -1, None), "failures"),
        (lambda: EngineEvidence(A, 0, 0, 0.0), "median_latency_s"),
    ],
)
def test_invalid_band_and_evidence_are_refused(build, field):
    with pytest.raises(ValueError, match=field):
        build()


def test_duplicate_engines_are_refused():
    with pytest.raises(ValueError, match="duplicate engine_id"):
        EvidenceWeighting().factors([_evidence(A), _evidence(A)])


def test_weighting_satisfies_its_interface():
    assert isinstance(EvidenceWeighting(), EvidenceWeightingInterface)


def test_weights_derived_is_a_withheld_ledger_kind():
    # Kinds are only ever appended, so a later kind sits behind this one.
    kinds = list(EventKind)
    assert kinds.index(EventKind.LANE_CAPACITY_CHANGED) < kinds.index(EventKind("WeightsDerived"))
    assert EventKind.WEIGHTS_DERIVED in PublicationPolicy.WITHHELD_KINDS


def _candidate(base_weight, evidence_factor):
    return Candidate(A, base_weight, 0, 0, 1.0, 1.0, 1.0, 1.0, evidence_factor=evidence_factor)


def test_evidence_factor_scales_effective_weight():
    assert _candidate(10, 0.5).effective_weight == 5
    assert _candidate(1, 0.01).effective_weight == 1
    assert Candidate(A, 10, 0, 0, 1.0, 1.0, 1.0, 1.0).evidence_factor == 1.0
