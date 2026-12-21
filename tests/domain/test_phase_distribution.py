# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase distributions: nearest-rank order statistics over measured phase totals (issue #843)."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_distribution import (
    PhaseDistribution,
)
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.distribution import Distribution
from vibey.domain.engine.services.interfaces.distribution_interface import DistributionInterface
from vibey.domain.engine.services.interfaces.phase_distribution_projection_interface import (
    PhaseDistributionProjectionInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_distribution_projection import PhaseDistributionProjection
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.domain.engine.services.phase_timing import PhaseTiming

PROJECT_A = uuid4()
PROJECT_B = uuid4()
T0 = datetime(2026, 9, 18, 9, 0, tzinfo=UTC)


def _event(
    seq: int,
    kind: EventKind,
    *,
    phase: StoredPhase,
    cycle: int = 1,
    at: datetime = T0,
    payload: dict[str, object] | None = None,
    project_id: UUID = PROJECT_A,
) -> LedgerEvent:
    body = payload if payload is not None else {}
    return LedgerEvent(
        event_id=uuid4(),
        project_id=project_id,
        cycle=cycle,
        phase=phase,
        seq=seq,
        kind=kind,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=at,
        payload=body,
        digest=Ledger.digest_event(body),
    )


def _moved(
    seq: int, to: StoredPhase, *, at: datetime = T0, project_id: UUID = PROJECT_A
) -> LedgerEvent:
    return _event(
        seq,
        EventKind.PHASE_TRANSITIONED,
        phase=to,
        at=at,
        payload={"from": "unused", "to": to.value, "cycle": 1, "guard": None},
        project_id=project_id,
    )


def _turn(
    seq: int, phase: StoredPhase, cost: float, *, at: datetime = T0, project_id: UUID = PROJECT_A
) -> LedgerEvent:
    return _event(
        seq,
        EventKind.TURN_COMPLETED,
        phase=phase,
        at=at,
        payload={"cost_usd": cost},
        project_id=project_id,
    )


def _spent(seq: int, phase: StoredPhase, dollars: float, *, at: datetime = T0) -> LedgerEvent:
    return _event(seq, EventKind.BUDGET_SPENT, phase=phase, at=at, payload={"dollars": dollars})


def _after(seconds: int) -> datetime:
    return T0 + timedelta(seconds=seconds)


def _project_a() -> list[LedgerEvent]:
    return [
        _moved(1, Phase.DESIGN),
        _spent(2, Phase.DESIGN, 1.0),
        _moved(3, Phase.BUILD, at=_after(60)),
        _turn(4, Phase.BUILD, 2.0, at=_after(61)),
        _moved(5, Phase.REVIEW, at=_after(160)),
        _moved(6, Phase.BUILD, at=_after(170)),
        _turn(7, Phase.BUILD, 3.0, at=_after(171)),
        _moved(8, Phase.REVIEW, at=_after(370)),
        _moved(9, Phase.DONE, at=_after(400)),
    ]


def _project_b() -> list[LedgerEvent]:
    return [
        _moved(1, Phase.DESIGN, project_id=PROJECT_B),
        _moved(2, Phase.BUILD, at=_after(120), project_id=PROJECT_B),
        _turn(3, Phase.BUILD, 7.0, at=_after(121), project_id=PROJECT_B),
        _moved(4, Phase.REVIEW, at=_after(1000), project_id=PROJECT_B),
    ]


def _row(rows: Sequence[PhaseDistribution], phase: StoredPhase) -> PhaseDistribution:
    return next(row for row in rows if row.phase == phase)


def _stats(d: DistributionInterface) -> tuple[object, ...]:
    return (d.count, d.minimum, d.median, d.p90, d.maximum)


def test_nearest_rank_of_one_to_ten() -> None:
    shuffled = [7.0, 1.0, 10.0, 4.0, 9.0, 2.0, 8.0, 3.0, 6.0, 5.0]
    assert Distribution.of(shuffled) == Distribution(10, 1, 5, 9, 10)


def test_a_single_sample_is_every_statistic() -> None:
    assert Distribution.of([3.5]) == Distribution(1, 3.5, 3.5, 3.5, 3.5)


def test_an_empty_distribution_is_unknown_not_zero() -> None:
    assert Distribution.of([]) == Distribution(0, None, None, None, None)


def test_the_median_of_an_even_count_is_the_lower_middle() -> None:
    result = Distribution.of([4, 1, 3, 2])
    assert (result.median, result.p90) == (2, 4)


def test_each_measured_cycle_is_one_sample_per_phase() -> None:
    rows = PhaseTiming.phase_distributions().of_ledgers([_project_a(), _project_b()])
    assert [row.phase for row in rows] == [Phase.DESIGN, Phase.BUILD, Phase.REVIEW, Phase.DONE]
    design, build, review, done = rows
    assert _stats(design.seconds) == (2, 60, 60, 120, 120)
    assert _stats(design.dollars) == (2, 0.0, 0.0, 1.0, 1.0)
    assert design.unmeasured == 0
    assert _stats(build.seconds) == (2, 300, 300, 880, 880)
    assert _stats(build.dollars) == (2, 5.0, 5.0, 7.0, 7.0)
    assert build.unmeasured == 0
    assert _stats(review.seconds) == (1, 40, 40, 40, 40)
    assert _stats(review.dollars) == (1, 0.0, 0.0, 0.0, 0.0)
    assert review.unmeasured == 1
    assert _stats(done.seconds) == (0, None, None, None, None)
    assert _stats(done.dollars) == (0, None, None, None, None)
    assert done.unmeasured == 1


def test_the_order_of_the_timelines_changes_nothing() -> None:
    a, b = _project_a(), _project_b()
    assert PhaseTiming.phase_distributions().of_ledgers(
        [b, a]
    ) == PhaseTiming.phase_distributions().of_ledgers([a, b])


def test_an_unobserved_entry_is_counted_not_sampled() -> None:
    ledger = [
        _turn(1, Phase.BUILD, 1.0),
        _moved(2, Phase.REVIEW, at=_after(50)),
        _moved(3, Phase.DONE, at=_after(60)),
    ]
    rows = PhaseTiming.phase_distributions().of_ledgers([ledger])
    build, review = _row(rows, Phase.BUILD), _row(rows, Phase.REVIEW)
    assert build.seconds.count == 0
    assert build.unmeasured == 1
    assert review.seconds.count == 1
    assert review.seconds.median == 10


def test_a_clock_skewed_total_is_counted_not_sampled() -> None:
    ledger = [_moved(1, Phase.DESIGN, at=_after(100)), _moved(2, Phase.BUILD, at=T0)]
    design = _row(PhaseTiming.phase_distributions().of_ledgers([ledger]), Phase.DESIGN)
    assert design.seconds.count == 0
    assert design.unmeasured == 1


def test_unrecognized_phases_follow_known_ones_sorted_by_value() -> None:
    ledger = [
        _moved(1, UnrecognizedPhase("zeta")),
        _moved(2, UnrecognizedPhase("alpha"), at=_after(10)),
        _moved(3, Phase.DESIGN, at=_after(20)),
        _moved(4, Phase.DONE, at=_after(30)),
    ]
    rows = PhaseTiming.phase_distributions().of_ledgers([ledger])
    assert [row.phase for row in rows] == [
        Phase.DESIGN,
        Phase.DONE,
        UnrecognizedPhase("alpha"),
        UnrecognizedPhase("zeta"),
    ]


def test_a_mixed_project_ledger_is_refused() -> None:
    with pytest.raises(ValueError, match="per project"):
        PhaseTiming.phase_distributions().of_ledgers([_project_a() + _project_b()])


def test_distribute_takes_the_existing_projection() -> None:
    a = _project_a()
    assert PhaseDistributionProjection().distribute(
        [PhaseTiming.phase_timing().project(a)]
    ) == PhaseTiming.phase_distributions().of_ledgers([a])


def test_every_new_object_satisfies_its_declared_seam() -> None:
    rows = PhaseTiming.phase_distributions().of_ledgers([_project_a()])
    assert isinstance(PhaseTiming.phase_distributions(), PhaseDistributionProjectionInterface)
    assert isinstance(rows[0], PhaseDistribution)
    assert isinstance(rows[0].seconds, DistributionInterface)


def test_a_projection_uses_the_timing_it_is_given() -> None:
    timing = PhaseTiming.phase_timing()
    assert PhaseDistributionProjection(timing=timing)._timing is timing
