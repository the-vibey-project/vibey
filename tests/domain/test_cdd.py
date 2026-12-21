# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CDD distance D(R) and the trajectory classifier (ADR-0039, sub-doctrine 9.c, issue #498)."""

import json

import pytest

from vibey.domain.engine import cdd
from vibey.domain.engine.interfaces import CddDistanceInterface, TrajectoryClassifierInterface
from vibey.domain.engine.ledger import EventKind

D = cdd.CddDistance
CLASSIFIER = cdd.TrajectoryClassifier()


def test_known_total_and_unknowns() -> None:
    distance = D(2, 1, 0, None)
    assert distance.known_total == 3
    assert distance.unknowns == 1
    assert D(None, None, None, None).known_total == 0
    assert D(None, None, None, None).unknowns == 4
    assert D(0, 0, 0, 0).unknowns == 0


@pytest.mark.parametrize(
    ("parts", "name"),
    [
        ((-1, 0, 0, 0), "unverified_criteria"),
        ((0, -1, 0, 0), "failing_checks"),
        ((0, 0, -1, 0), "unresolved_blockers"),
        ((0, 0, 0, -1), "unrelated_changes"),
    ],
)
def test_a_negative_part_is_refused(parts: tuple[int, int, int, int], name: str) -> None:
    with pytest.raises(ValueError, match=f"{name} must be >= 0, got -1"):
        D(*parts)


_GOOD = {
    "unverified_criteria": 2,
    "failing_checks": 1,
    "unresolved_blockers": 0,
    "unrelated_changes": None,
}


@pytest.mark.parametrize(
    "distance",
    [D(2, 1, 0, None), D(0, 0, 0, 0), D(None, None, None, None), D(5, None, 3, 1)],
)
def test_the_payload_round_trips(distance: cdd.CddDistance) -> None:
    payload = distance.to_payload()
    assert list(payload) == [
        "unverified_criteria",
        "failing_checks",
        "unresolved_blockers",
        "unrelated_changes",
    ]
    assert cdd.CddDistance.from_payload(payload) == distance
    assert cdd.CddDistance.from_payload(json.loads(json.dumps(payload))) == distance


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (_GOOD, D(2, 1, 0, None)),
        ({**_GOOD, "future": 1}, D(2, 1, 0, None)),
        ({**_GOOD, "unverified_criteria": True}, None),
        ({**_GOOD, "failing_checks": False}, None),
        ({**_GOOD, "failing_checks": "1"}, None),
        ({**_GOOD, "failing_checks": 1.0}, None),
        ({**_GOOD, "unresolved_blockers": -1}, None),
        ({k: v for k, v in _GOOD.items() if k != "unrelated_changes"}, None),
        ({}, None),
    ],
    ids=[
        "good",
        "extra key ignored",
        "bool true",
        "bool false",
        "string",
        "float",
        "negative",
        "missing key",
        "empty",
    ],
)
def test_payload_reader_is_forward_compatible_and_strict(
    payload: dict[str, object], expected: cdd.CddDistance | None
) -> None:
    assert cdd.CddDistance.from_payload(payload) == expected


def test_first_measurement_is_neutral() -> None:
    for current in (D(0, 0, 0, 0), D(9, 9, 9, 9), D(None, None, None, None)):
        assert CLASSIFIER.classify(None, current) is cdd.Trajectory.NEUTRAL


@pytest.mark.parametrize(
    ("previous", "current", "expected"),
    [
        (D(2, 1, 0, None), D(2, 0, 0, None), cdd.Trajectory.CONVERGING),
        (D(2, 0, 0, None), D(2, 1, 0, None), cdd.Trajectory.DIVERGING),
        (D(2, 0, 0, None), D(2, 0, 0, None), cdd.Trajectory.NEUTRAL),
        (D(2, None, 0, None), D(2, 0, 0, None), cdd.Trajectory.CONVERGING),
        (D(2, 0, 0, None), D(2, None, 0, None), cdd.Trajectory.DIVERGING),
        (D(2, None, 0, None), D(1, 3, 0, None), cdd.Trajectory.CONVERGING),
        (D(None, None, None, None), D(None, None, None, None), cdd.Trajectory.NEUTRAL),
        (D(1, 1, 1, 1), D(0, 0, 0, 0), cdd.Trajectory.CONVERGING),
        (D(0, 0, 0, 0), D(0, 0, 0, 1), cdd.Trajectory.DIVERGING),
        (D(3, 0, 0, 0), D(2, 1, 0, 0), cdd.Trajectory.NEUTRAL),
        (D(1, None, None, None), D(1, 1, None, None), cdd.Trajectory.CONVERGING),
        (D(1, None, None, None), D(2, 1, None, None), cdd.Trajectory.DIVERGING),
    ],
    ids=[
        "3 less distance converges",
        "3 more distance diverges",
        "5 nothing moved is neutral",
        "4 a discovery step converges",
        "2 a lost fact diverges",
        "rule order: delta beats the unknown it discovered",
        "all unknown stays neutral",
        "everything fixed",
        "one new unrelated change",
        "moved between parts, net zero",
        "discovery with no movement",
        "rule order: growth beats discovery",
    ],
)
def test_classifier_rules(
    previous: cdd.CddDistance, current: cdd.CddDistance, expected: cdd.Trajectory
) -> None:
    assert CLASSIFIER.classify(previous, current) is expected


def test_a_lost_fact_outranks_a_better_total() -> None:
    previous = D(5, 0, 0, 0)
    current = D(0, None, 0, 0)
    assert CLASSIFIER.classify(previous, current) is cdd.Trajectory.DIVERGING


def test_the_scopes_and_trajectories_are_the_documented_vocabulary() -> None:
    assert [s.value for s in cdd.CddScope] == ["project", "phase", "epic", "item"]
    assert [t.value for t in cdd.Trajectory] == ["converging", "neutral", "diverging"]
    assert set(cdd.__all__) == {
        "CddDistance",
        "CddScope",
        "Trajectory",
        "TrajectoryClassifier",
        "TRAJECTORIES",
    }


def test_the_trajectory_kind_is_a_ledger_event_kind() -> None:
    assert EventKind("TrajectoryRecorded") is EventKind.TRAJECTORY_RECORDED


def test_values_and_classifier_satisfy_their_interfaces() -> None:
    assert isinstance(cdd.TRAJECTORIES, TrajectoryClassifierInterface)
    assert isinstance(cdd.TrajectoryClassifier(), TrajectoryClassifierInterface)
    assert isinstance(D(0, 0, 0, 0), CddDistanceInterface)
