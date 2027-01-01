# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Queue priority: who may move a job ahead, and what moves with it (ADR-0054)."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Final
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, rule

from vibey.domain.engine.models.bump_plan import BumpPlan
from vibey.domain.engine.models.caller import Caller
from vibey.domain.engine.models.dependency_cannot_finish import DependencyCannotFinish
from vibey.domain.engine.models.dependency_cycle import DependencyCycle
from vibey.domain.engine.models.dependents_still_bumped import DependentsStillBumped
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.not_reorderable import NotReorderable
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import (
    PriorityChange,
)
from vibey.domain.engine.models.priority_context import (
    PriorityContext,
)
from vibey.domain.engine.models.priority_decision import (
    PriorityDecision,
)
from vibey.domain.engine.models.priority_refusal import (
    PriorityRefusal,
)
from vibey.domain.engine.models.priority_refused import PriorityRefused
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.models.reorder_conflict import ReorderConflict
from vibey.domain.engine.models.reorder_refused import ReorderRefused
from vibey.domain.engine.models.unbump_plan import UnbumpPlan
from vibey.domain.engine.models.unknown_job import UnknownJob
from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.bump_planner import BumpPlanner
from vibey.domain.engine.services.claim_order import ClaimOrder
from vibey.domain.engine.services.interfaces.bump_planner_interface import BumpPlannerInterface
from vibey.domain.engine.services.interfaces.claim_order_interface import ClaimOrderInterface
from vibey.domain.engine.services.interfaces.priority_grant_interface import PriorityGrantInterface
from vibey.domain.engine.services.interfaces.unbump_planner_interface import UnbumpPlannerInterface
from vibey.domain.engine.services.priority_grant import PriorityGrant
from vibey.domain.engine.services.queue_priority import QueuePriority
from vibey.domain.engine.services.unbump_planner import UnbumpPlanner

T0 = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)
OWNER = Caller(uid=501, name="adam")
STRANGER = Caller(uid=502, name="mallory")
ANCHOR = "/repo/vibey.toml"


def _id(n: int) -> UUID:
    return UUID(int=n)


def _job(
    n: int,
    *,
    state: JobState | UnrecognizedJobState = JobState.READY,
    bump_seq: int | None = None,
    named: bool = True,
    priority: int = 0,
    after: int = 0,
    deps: tuple[int, ...] = (),
    phase_known: bool = True,
) -> QueuedJob:
    return QueuedJob(
        id=_id(n),
        state=state,
        priority=priority,
        run_after=T0 + timedelta(seconds=after),
        bump_seq=bump_seq,
        depends_on=tuple(_id(d) for d in deps),
        bump_named=named and bump_seq is not None,
        phase_known=phase_known,
    )


def _index(*jobs: QueuedJob) -> Mapping[UUID, QueuedJob]:
    return {job.id: job for job in jobs}


def _grant(*declared: str, owner: int | None = OWNER.uid) -> PriorityGrant:
    return PriorityGrant(declared, owner_uid=owner, anchor=ANCHOR)


# -- the shared instances and values satisfy their declared seams ----------------------


def test_every_shared_instance_and_value_satisfies_its_interface() -> None:
    from vibey.domain.engine.models.queue_config import QueueConfig

    assert isinstance(QueuePriority.claim_order(), ClaimOrderInterface)
    assert isinstance(QueuePriority.bump_planner(), BumpPlannerInterface)
    assert isinstance(QueuePriority.unbump_planner(), UnbumpPlannerInterface)
    assert isinstance(_grant(), PriorityGrantInterface)
    assert isinstance(OWNER, Caller)
    assert isinstance(_grant().decide(None, OWNER), PriorityDecision)
    assert isinstance(_job(1), QueuedJob)
    assert isinstance(BumpPlan(target=_id(1), moved=()), BumpPlan)
    assert isinstance(UnbumpPlan(target=_id(1), moved=()), UnbumpPlan)
    moved = MovedJob(job_id=_id(1), bump_seq=1, previous=None)
    assert isinstance(moved, MovedJob)
    change = PriorityChange(
        action=PriorityAction.BUMP, requested_by="operator:adam", target=_id(1), moved=(moved,)
    )
    assert isinstance(change, PriorityChange)
    context = PriorityContext(
        project_id=_id(9), cycle=1, phase=Phase.BUILD, requested_by="account:mallory"
    )
    assert isinstance(context, PriorityContext)
    refusal = PriorityRefusal(
        context=context, job_id=None, action=PriorityAction.ENQUEUE, reason="no"
    )
    assert isinstance(refusal, PriorityRefusal)
    assert isinstance(QueueConfig(), QueueConfig)
    assert frozenset(JobState) == QueuePriority.FINISHED_STATES | QueuePriority.MOVABLE_STATES


# -- who may reorder the queue (contract item 4) ----------------------------------------


def test_the_account_that_owns_the_reviewed_config_is_the_operator() -> None:
    decision = _grant().decide(None, OWNER)
    assert decision.admitted
    assert decision.principal == "operator:adam"
    assert decision.reason == ""


def test_any_other_account_naming_no_source_is_refused() -> None:
    decision = _grant("storm").decide(None, STRANGER)
    assert not decision.admitted
    assert decision.principal == "account:mallory"
    assert "does not own /repo/vibey.toml" in decision.reason
    assert "[queue.priority] sources" in decision.reason


def test_a_declared_source_is_admitted_only_from_the_owner_account() -> None:
    grant = _grant("storm", "nightly")
    admitted = grant.decide("storm", OWNER)
    assert admitted.admitted and admitted.principal == "source:storm"
    borrowed = grant.decide("storm", STRANGER)
    assert not borrowed.admitted
    assert borrowed.principal == "source:storm"
    assert "named by the account mallory" in borrowed.reason
    assert grant.declared == frozenset({"storm", "nightly"})
    assert grant.anchor == ANCHOR


def test_an_undeclared_source_is_refused_even_from_the_owner() -> None:
    decision = _grant("storm").decide("github-label", OWNER)
    assert not decision.admitted
    assert decision.principal == "source:github-label"
    assert "(declared: storm)" in decision.reason
    assert "(declared: none)" in _grant().decide("Storm", OWNER).reason


def test_an_anchor_nobody_owns_admits_nobody() -> None:
    assert not _grant("storm", owner=None).decide(None, OWNER).admitted
    assert not _grant("storm", owner=None).decide("storm", OWNER).admitted


# -- claim order --------------------------------------------------------------------------


def test_claim_order_puts_every_bumped_job_first_in_bump_order() -> None:
    plain_high = _job(1, priority=100)
    early = _job(2, after=-60)
    bumped_second = _job(3, bump_seq=9, priority=-5)
    bumped_first = _job(4, bump_seq=2, after=60)
    ordered = QueuePriority.claim_order().sort([plain_high, early, bumped_second, bumped_first])
    assert [job.id for job in ordered] == [_id(4), _id(3), _id(1), _id(2)]


def test_claim_order_among_unbumped_jobs_is_priority_then_run_after_then_id() -> None:
    order = ClaimOrder()
    a = _job(7, priority=1, after=30)
    b = _job(5, priority=1, after=10)
    c = _job(6, priority=1, after=10)
    d = _job(8, priority=2, after=99)
    assert [job.id for job in order.sort([a, b, c, d])] == [_id(8), _id(5), _id(6), _id(7)]


# -- bumping (contract items 1-3) ----------------------------------------------------------


def test_bumping_a_lone_job_moves_just_that_job() -> None:
    plan = QueuePriority.bump_planner().plan(_id(1), _index(_job(1)))
    assert plan == BumpPlan(target=_id(1), moved=(_id(1),))


def test_bumping_pulls_unfinished_dependencies_forward_first_and_transitively() -> None:
    jobs = _index(
        _job(1),
        _job(2, deps=(1,)),
        _job(4, state=JobState.SUCCEEDED),
        _job(3, deps=(2, 4)),
    )
    assert QueuePriority.bump_planner().plan(_id(3), jobs).moved == (_id(1), _id(2), _id(3))


def test_pulled_dependencies_keep_their_relative_claim_order() -> None:
    jobs = _index(
        _job(1, after=10),
        _job(2, after=20),
        _job(3, priority=5),
        _job(9, deps=(1, 2, 3)),
    )
    assert QueuePriority.bump_planner().plan(_id(9), jobs).moved == (_id(3), _id(1), _id(2), _id(9))


def test_a_diamond_moves_each_shared_dependency_once() -> None:
    jobs = _index(_job(1), _job(2, deps=(1,)), _job(3, deps=(1,)), _job(4, deps=(2, 3)))
    assert QueuePriority.bump_planner().plan(_id(4), jobs).moved == (_id(1), _id(2), _id(3), _id(4))


def test_running_and_parked_dependencies_are_pulled_forward_too() -> None:
    jobs = _index(
        _job(1, state=JobState.LEASED),
        _job(2, state=JobState.AWAITING_HUMAN),
        _job(3, state=JobState.AWAITING_CAPACITY),
        _job(4, deps=(1, 2, 3)),
    )
    assert set(QueuePriority.bump_planner().plan(_id(4), jobs).moved) == {
        _id(1),
        _id(2),
        _id(3),
        _id(4),
    }


def test_already_bumped_dependencies_keep_their_place() -> None:
    jobs = _index(_job(1, bump_seq=4), _job(2, deps=(1,)))
    plan = QueuePriority.bump_planner().plan(_id(2), jobs)
    assert plan.moved == (_id(2),)
    assert plan.kept == (_id(1),)
    assert not plan.named


def test_bumping_a_job_already_bumped_by_name_moves_nothing() -> None:
    plan = QueuePriority.bump_planner().plan(_id(1), _index(_job(1, bump_seq=3)))
    assert plan == BumpPlan(target=_id(1), moved=())


def test_bumping_a_pulled_job_by_name_keeps_its_place_and_marks_it_named() -> None:
    plan = QueuePriority.bump_planner().plan(_id(1), _index(_job(1, bump_seq=3, named=False)))
    assert plan.moved == ()
    assert plan.named


@pytest.mark.parametrize(
    "state",
    [JobState.FAILED, JobState.CANCELLED, UnrecognizedJobState("quarantined")],
)
def test_a_dependency_that_can_never_finish_refuses_the_bump_naming_it(
    state: JobState | UnrecognizedJobState,
) -> None:
    jobs = _index(_job(1, state=state), _job(2, deps=(1,)), _job(3, deps=(2,)))
    with pytest.raises(DependencyCannotFinish) as caught:
        QueuePriority.bump_planner().plan(_id(3), jobs)
    assert caught.value.blockers == ((_id(1), state.value),)
    assert str(_id(1)) in str(caught.value) and state.value in str(caught.value)


@pytest.mark.parametrize(
    "state",
    [JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED, UnrecognizedJobState("q")],
)
def test_a_finished_or_unknown_target_cannot_be_bumped(
    state: JobState | UnrecognizedJobState,
) -> None:
    with pytest.raises(NotReorderable) as caught:
        QueuePriority.bump_planner().plan(_id(1), _index(_job(1, state=state)))
    assert caught.value.job_id == _id(1)
    assert state.value in str(caught.value)


def test_re_enqueueing_a_finished_job_is_a_no_op_when_asked_for() -> None:
    jobs = _index(_job(1, state=JobState.SUCCEEDED))
    assert QueuePriority.bump_planner().plan(_id(1), jobs, finished_ok=True) == BumpPlan(
        target=_id(1), moved=()
    )
    with pytest.raises(NotReorderable):
        QueuePriority.bump_planner().plan(
            _id(1), _index(_job(1, state=UnrecognizedJobState("q"))), finished_ok=True
        )


def test_a_job_in_an_unknown_phase_is_never_written() -> None:
    with pytest.raises(NotReorderable, match="phase"):
        QueuePriority.bump_planner().plan(_id(1), _index(_job(1, phase_known=False)))
    with pytest.raises(NotReorderable, match="phase") as caught:
        QueuePriority.bump_planner().plan(
            _id(2), _index(_job(1, phase_known=False), _job(2, deps=(1,)))
        )
    assert caught.value.job_id == _id(1)


def test_a_job_missing_from_the_snapshot_is_a_caller_bug() -> None:
    with pytest.raises(LookupError, match="not in the snapshot"):
        QueuePriority.bump_planner().plan(_id(1), _index(_job(2)))
    with pytest.raises(LookupError, match="not in the snapshot"):
        QueuePriority.bump_planner().plan(_id(2), _index(_job(2, deps=(1,))))


def test_a_dependency_cycle_is_refused_naming_only_the_ring() -> None:
    jobs = _index(_job(1, deps=(2,)), _job(2, deps=(1,)), _job(3, deps=(1,)))
    with pytest.raises(DependencyCycle) as caught:
        BumpPlanner().plan(_id(3), jobs)
    assert set(caught.value.job_ids) == {_id(1), _id(2)}


# -- un-bumping (contract item 6) -----------------------------------------------------------


def test_unbumping_returns_a_lone_job_to_normal_order() -> None:
    assert QueuePriority.unbump_planner().plan(_id(1), _index(_job(1, bump_seq=3))).moved == (
        _id(1),
    )


def test_unbumping_a_job_that_is_not_bumped_moves_nothing() -> None:
    assert QueuePriority.unbump_planner().plan(_id(1), _index(_job(1))) == UnbumpPlan(
        target=_id(1), moved=()
    )


def test_unbumping_undoes_exactly_what_the_bump_pulled_forward() -> None:
    # 3 was bumped by name and pulled 1 and 2 forward; 5 was bumped by name on its own
    # and is a dependency of 3 as well. Un-bumping 3 returns 3, 2 and 1 -- not 5.
    jobs = _index(
        _job(1, bump_seq=1, named=False),
        _job(2, bump_seq=2, named=False, deps=(1,)),
        _job(5, bump_seq=3),
        _job(3, bump_seq=4, deps=(2, 5)),
        _job(9),
    )
    assert UnbumpPlanner().plan(_id(3), jobs).moved == (_id(3), _id(1), _id(2))


def test_a_pulled_dependency_another_named_job_needs_stays_bumped() -> None:
    # 1 was pulled in for 3, and 4 (bumped later, by name) needs it too.
    jobs = _index(
        _job(1, bump_seq=1, named=False),
        _job(3, bump_seq=2, deps=(1,)),
        _job(4, bump_seq=3, deps=(1,)),
    )
    assert QueuePriority.unbump_planner().plan(_id(3), jobs).moved == (_id(3),)


def test_the_reviewers_sequence_leaves_no_orphan() -> None:
    """x, d, a (needs d), b (needs d): bump a, bump b, un-bump a, un-bump b. d must
    leave with b -- nothing needs it once no named job does."""
    machine = _Lane(
        [_job(1), _job(2), _job(3, deps=(2,)), _job(4, deps=(2,))]
    )  # x=1, d=2, a=3, b=4
    machine.bump(_id(3))
    machine.bump(_id(4))
    assert machine.unbump(_id(3)) == (_id(3),)
    assert machine.bumped() == {_id(2), _id(4)}
    assert machine.unbump(_id(4)) == (_id(4), _id(2))
    assert machine.bumped() == set()


def test_a_diamond_keeps_what_the_remaining_named_job_still_needs() -> None:
    # a needs b and c; b and c need d. Bump a, then bump b by name; un-bump a: b stays
    # named, d stays for b, and c -- needed only by a -- leaves.
    lane = _Lane([_job(4), _job(2, deps=(4,)), _job(3, deps=(4,)), _job(1, deps=(2, 3))])
    lane.bump(_id(1))
    lane.bump(_id(2))
    assert lane.unbump(_id(1)) == (_id(1), _id(3))
    assert lane.bumped() == {_id(2), _id(4)} == lane.derived()


def test_a_dependency_that_finishes_mid_sequence_leaves_the_lane_quietly() -> None:
    lane = _Lane([_job(1), _job(2, deps=(1,))])
    lane.bump(_id(2))
    assert lane.finish(_id(1))
    assert not lane.finish(_id(1)), "already finished"
    assert lane.bumped() == {_id(2)} == lane.derived()
    assert lane.unbump(_id(2)) == (_id(2),)
    assert lane.bumped() == set()


def test_an_unbump_clears_every_pulled_job_nothing_named_still_needs() -> None:
    # 5 is a pulled job no named job needs (its puller ended some other way): the next
    # un-bump re-derives the lane and sweeps it too, apart from what it itself released.
    jobs = _index(
        _job(1, bump_seq=1, named=False),
        _job(3, bump_seq=2, deps=(1,)),
        _job(5, bump_seq=3, named=False),
    )
    plan = QueuePriority.unbump_planner().plan(_id(3), jobs)
    assert plan.moved == (_id(3), _id(1))
    assert plan.swept == (_id(5),)


def test_unbumping_a_job_a_bumped_job_needs_is_refused_naming_the_dependents() -> None:
    jobs = _index(
        _job(1, bump_seq=1, named=False),
        _job(2, deps=(1,)),
        _job(3, bump_seq=2, deps=(2,)),
        _job(4, bump_seq=3, deps=(1,)),
        _job(6, bump_seq=5, deps=(1,), state=JobState.SUCCEEDED),
    )
    with pytest.raises(DependentsStillBumped) as caught:
        QueuePriority.unbump_planner().plan(_id(1), jobs)
    assert caught.value.dependents == (_id(3), _id(4))
    assert "un-bump them first" in str(caught.value)


def test_a_finished_or_missing_target_cannot_be_unbumped() -> None:
    with pytest.raises(NotReorderable):
        QueuePriority.unbump_planner().plan(
            _id(1), _index(_job(1, bump_seq=2, state=JobState.SUCCEEDED))
        )
    with pytest.raises(LookupError):
        QueuePriority.unbump_planner().plan(_id(1), _index())


def test_an_unbump_leaves_a_job_in_an_unknown_phase_and_says_so() -> None:
    """Finding 4: one unknown-phase job it would clear must not refuse the whole request;
    it is left where it is, never written, and named as skipped."""
    jobs = _index(
        _job(1, bump_seq=1, named=False, phase_known=False),
        _job(2, bump_seq=2, deps=(1,)),
        _job(3, bump_seq=3),
    )
    plan = QueuePriority.unbump_planner().plan(_id(2), jobs)
    assert plan.moved == (_id(2),)
    assert plan.skipped == (_id(1),)
    # An unknown-phase orphan outside the target's closure does not block either.
    other = QueuePriority.unbump_planner().plan(_id(3), jobs)
    assert other.moved == (_id(3),) and other.skipped == ()


# -- a named job that ends without finishing its dependencies (finding 2) ----------------


def _orphaned() -> Mapping[UUID, QueuedJob]:
    """d (1) was pulled in for a (2); a was then cancelled. x (3) is a plain job."""
    return _index(
        _job(1, bump_seq=1, named=False),
        _job(2, bump_seq=2, deps=(1,), state=JobState.CANCELLED),
        _job(3),
    )


def test_any_bump_sweeps_what_a_cancelled_named_job_left_behind() -> None:
    plan = QueuePriority.bump_planner().plan(_id(3), _orphaned())
    assert plan.moved == (_id(3),)
    assert plan.swept == (_id(1),)
    finished = QueuePriority.bump_planner().plan(_id(2), _orphaned(), finished_ok=True)
    assert finished.moved == () and finished.swept == (_id(1),)


def test_an_unbump_of_a_job_that_is_not_bumped_still_sweeps() -> None:
    plan = QueuePriority.unbump_planner().plan(_id(3), _orphaned())
    assert plan.moved == ()
    assert plan.swept == (_id(1),)


def test_a_bump_keeps_an_orphan_it_needs_rather_than_sweeping_it() -> None:
    jobs = dict(_orphaned())
    jobs[_id(4)] = _job(4, deps=(1,))
    plan = QueuePriority.bump_planner().plan(_id(4), jobs)
    assert plan.moved == (_id(4),) and plan.kept == (_id(1),) and plan.swept == ()


def test_a_sweep_skips_a_job_in_an_unknown_phase() -> None:
    jobs = dict(_orphaned())
    jobs[_id(1)] = _job(1, bump_seq=1, named=False, phase_known=False)
    plan = QueuePriority.bump_planner().plan(_id(3), jobs)
    assert plan.swept == () and plan.skipped == (_id(1),)


def _through_an_unknown_state() -> Mapping[UUID, QueuedJob]:
    """a (3) named needs c (2), which needs d (1); both pulled. c is now in a state a
    newer vibey wrote. x (4) is a plain job."""
    return _index(
        _job(1, bump_seq=1, named=False),
        _job(2, bump_seq=2, named=False, deps=(1,), state=UnrecognizedJobState("future")),
        _job(3, bump_seq=3, deps=(2,)),
        _job(4),
    )


def test_the_lane_runs_through_a_dependency_in_an_unknown_state() -> None:
    plan = QueuePriority.bump_planner().plan(_id(4), _through_an_unknown_state())
    assert plan.moved == (_id(4),) and plan.swept == () and plan.skipped == ()


def test_an_unbump_is_refused_while_a_named_job_needs_it_through_an_unknown_state() -> None:
    with pytest.raises(DependentsStillBumped) as refused:
        QueuePriority.unbump_planner().plan(_id(1), _through_an_unknown_state())
    # a, named; and c itself, which this vibey cannot write and which still needs d.
    assert refused.value.dependents == (_id(2), _id(3))


def test_an_orphan_in_an_unknown_state_is_left_in_the_lane_and_named() -> None:
    jobs = dict(_orphaned())
    jobs[_id(1)] = _job(1, bump_seq=1, named=False, state=UnrecognizedJobState("future"))
    plan = QueuePriority.bump_planner().plan(_id(3), jobs)
    assert plan.swept == () and plan.skipped == (_id(1),)


def _skipped_needing_a_known_job() -> Mapping[UUID, QueuedJob]:
    """a (3), named, needed u (2), which needs d (1); a was then cancelled, so u and d are
    orphans. u is in a phase this vibey does not know. x (4) is a plain job."""
    return _index(
        _job(1, bump_seq=1, named=False),
        _job(2, bump_seq=2, named=False, deps=(1,), phase_known=False),
        _job(3, bump_seq=3, deps=(2,), state=JobState.CANCELLED),
        _job(4),
    )


def test_a_sweep_leaves_what_a_skipped_job_still_needs() -> None:
    plan = QueuePriority.bump_planner().plan(_id(4), _skipped_needing_a_known_job())
    assert plan.swept == () and plan.skipped == (_id(1), _id(2))
    unbump = QueuePriority.unbump_planner().plan(_id(4), _skipped_needing_a_known_job())
    assert unbump.swept == () and unbump.skipped == (_id(1), _id(2))


def test_an_unbump_is_refused_while_a_job_it_cannot_write_needs_it() -> None:
    jobs = dict(_skipped_needing_a_known_job())
    jobs[_id(1)] = _job(1, bump_seq=1)  # d itself named: un-bumping it would strand u
    with pytest.raises(DependentsStillBumped) as refused:
        QueuePriority.unbump_planner().plan(_id(1), jobs)
    assert refused.value.dependents == (_id(2),)


# -- the records a change leaves behind -------------------------------------------------------


def test_a_change_reports_whether_anything_changed() -> None:
    moved = PriorityChange(
        action=PriorityAction.BUMP,
        requested_by="operator:adam",
        target=_id(1),
        moved=(MovedJob(job_id=_id(1), bump_seq=7, previous=None),),
    )
    assert moved.changed
    named = PriorityChange(
        action=PriorityAction.BUMP,
        requested_by="operator:adam",
        target=_id(1),
        moved=(),
        named=True,
    )
    assert named.changed
    still = PriorityChange(
        action=PriorityAction.UNBUMP, requested_by="source:storm", target=_id(1), moved=()
    )
    assert not still.changed
    assert still.note == "" and still.kept == ()


def test_every_refusal_is_a_reorder_refusal_and_says_what_happened() -> None:
    errors: list[ReorderRefused] = [
        UnknownJob(_id(5)),
        NotReorderable(_id(5), "why"),
        DependencyCycle((_id(1),)),
        DependencyCannotFinish(_id(5), ((_id(1), "failed"),)),
        DependentsStillBumped(_id(5), (_id(6),)),
        ReorderConflict(_id(5)),
        PriorityRefused("account:mallory", "not the operator"),
    ]
    assert all(isinstance(error, VibeyError) for error in errors)
    assert str(errors[0]) == f"unknown job {_id(5)}"
    assert "retry" in str(errors[5])
    refused = errors[6]
    assert isinstance(refused, PriorityRefused)
    assert refused.requested_by == "account:mallory"
    assert str(refused) == "refused: not the operator"


# -- properties ------------------------------------------------------------------------------

_STATES = st.sampled_from(
    [JobState.READY, JobState.READY, JobState.LEASED, JobState.AWAITING_HUMAN, JobState.SUCCEEDED]
)


@st.composite
def _dag(draw: st.DrawFn) -> tuple[Mapping[UUID, QueuedJob], UUID]:
    """A random acyclic queue: job n may depend only on jobs numbered below it."""
    size = draw(st.integers(min_value=1, max_value=12))
    jobs: dict[UUID, QueuedJob] = {}
    for n in range(1, size + 1):
        deps = (
            draw(st.lists(st.integers(min_value=1, max_value=n - 1), max_size=3)) if n > 1 else []
        )
        jobs[_id(n)] = _job(
            n,
            state=draw(_STATES) if n < size else JobState.READY,
            bump_seq=draw(st.one_of(st.none(), st.integers(min_value=1, max_value=50))),
            priority=draw(st.integers(min_value=-2, max_value=2)),
            after=draw(st.integers(min_value=-5, max_value=5)),
            deps=tuple(deps),
        )
    return jobs, _id(size)


@given(_dag())
def test_every_planned_dependency_is_bumped_before_whatever_needs_it(
    case: tuple[Mapping[UUID, QueuedJob], UUID],
) -> None:
    jobs, target = case
    plan = QueuePriority.bump_planner().plan(target, jobs)
    order = [*plan.kept, *plan.moved]
    assert len(order) == len(set(order))
    position = {job_id: index for index, job_id in enumerate(plan.moved)}
    for job_id in plan.moved:
        for dep in jobs[job_id].depends_on:
            if dep in position:
                assert position[dep] < position[job_id]
    for job_id in order:
        assert jobs[job_id].state in QueuePriority.MOVABLE_STATES


@given(_dag())
def test_a_bump_then_an_unbump_leaves_the_queue_as_it_was(
    case: tuple[Mapping[UUID, QueuedJob], UUID],
) -> None:
    """Contract item 6 as a property: starting from nothing bumped, an un-bump clears
    exactly what the bump moved."""
    jobs, target = case
    lane = _Lane([_unbumped(job) for job in jobs.values()])
    moved = set(lane.bump(target))
    assert set(lane.unbump(target)) == moved
    assert lane.bumped() == set()


_FUTURE: Final = UnrecognizedJobState("future")


def _live(job: QueuedJob) -> bool:
    return job.state not in QueuePriority.FINISHED_STATES


def _writable(job: QueuedJob) -> bool:
    return job.phase_known and isinstance(job.state, JobState)


def _unbumped(job: QueuedJob) -> QueuedJob:
    return QueuedJob(
        id=job.id,
        state=job.state,
        priority=job.priority,
        run_after=job.run_after,
        depends_on=job.depends_on,
    )


class _Lane:
    """An in-memory queue the planners' plans are applied to, as the store applies them."""

    def __init__(self, jobs: list[QueuedJob]) -> None:
        self.jobs: dict[UUID, QueuedJob] = {job.id: job for job in jobs}
        self.seq = 0

    def _set(
        self,
        job_id: UUID,
        *,
        seq: int | None,
        named: bool,
        state: JobState | UnrecognizedJobState | None = None,
        phase_known: bool | None = None,
    ) -> None:
        job = self.jobs[job_id]
        self.jobs[job_id] = QueuedJob(
            id=job.id,
            state=state or job.state,
            priority=job.priority,
            run_after=job.run_after,
            bump_seq=seq,
            depends_on=job.depends_on,
            bump_named=named,
            phase_known=job.phase_known if phase_known is None else phase_known,
        )

    def bump(self, target: UUID) -> tuple[UUID, ...]:
        """As the store bumps: a finished target is a recorded no-op (which still sweeps),
        and a refusal changes nothing."""
        try:
            plan = QueuePriority.bump_planner().plan(target, self.jobs, finished_ok=True)
        except (NotReorderable, DependencyCannotFinish):
            return ()
        for moving in plan.moved:
            self.seq += 1
            self._set(moving, seq=self.seq, named=moving == target)
        if plan.named:
            self._set(target, seq=self.jobs[target].bump_seq, named=True)
        for gone in plan.swept:
            self._set(gone, seq=None, named=False)
        return plan.moved

    def unbump(self, target: UUID) -> tuple[UUID, ...] | None:
        try:
            plan = QueuePriority.unbump_planner().plan(target, self.jobs)
        except (DependentsStillBumped, NotReorderable):
            return None
        for moving in (*plan.moved, *plan.swept):
            self._set(moving, seq=None, named=False)
        return plan.moved

    def end(self, job_id: UUID, state: JobState) -> bool:
        """End an unfinished job without it succeeding -- cancelled, or failed out of
        attempts -- whatever its dependencies are doing."""
        job = self.jobs[job_id]
        if not job.movable:
            return False
        self._set(job_id, seq=job.bump_seq, named=job.bump_named, state=state)
        return True

    def drift(self, job_id: UUID, *, state: bool) -> bool:
        """A newer vibey moves an unfinished job into a state -- or a phase -- this one has
        no member for. Its lane membership is whatever it was."""
        job = self.jobs[job_id]
        if not _live(job):
            return False
        if state:
            self._set(job_id, seq=job.bump_seq, named=job.bump_named, state=_FUTURE)
        else:
            self._set(job_id, seq=job.bump_seq, named=job.bump_named, phase_known=False)
        return True

    def finish(self, job_id: UUID) -> bool:
        """Run a job to success, as a worker would -- only once its dependencies have."""
        job = self.jobs[job_id]
        if not job.movable or any(self.jobs[d].movable for d in job.depends_on):
            return False
        self._set(job_id, seq=job.bump_seq, named=job.bump_named, state=JobState.SUCCEEDED)
        return True

    def bumped(self) -> set[UUID]:
        """The lane as it stands: every unfinished job holding a place -- one in a state
        this vibey does not know is not finished, so it counts."""
        return {job.id for job in self.jobs.values() if job.bumped and _live(job)}

    def _closure(self, roots: set[UUID]) -> set[UUID]:
        """`roots` and every unfinished job they depend on, transitively."""
        lane: set[UUID] = set()
        stack = list(roots)
        while stack:
            job_id = stack.pop()
            if job_id not in lane:
                lane.add(job_id)
                stack.extend(d for d in self.jobs[job_id].depends_on if _live(self.jobs[d]))
        return lane

    def derived(self) -> set[UUID]:
        """The lane by definition: the unfinished named set plus every unfinished
        transitive dependency of it."""
        return self._closure({job.id for job in self.jobs.values() if job.named and _live(job)})

    def stuck(self) -> set[UUID]:
        """What no request may clear: every lane member this vibey cannot write, and
        everything such a member still needs."""
        return self._closure(
            {
                job.id
                for job in self.jobs.values()
                if job.bumped and _live(job) and not _writable(job)
            }
        )


# -- the lane is its derivation, over any sequence of bumps and un-bumps (items 3, 6) ------


class QueueMachine(RuleBasedStateMachine):
    """Random bumps and un-bumps over a random acyclic queue, overlapping freely.

    After every step the lane is exactly its derivation -- the named set plus all its
    unfinished transitive dependencies -- so every dependency of a bumped job is bumped and
    no orphan remains; and un-bumping every named job clears the lane.
    """

    def __init__(self) -> None:
        super().__init__()
        self.lane = _Lane([])

    @initialize(
        deps=st.lists(
            st.lists(st.integers(min_value=0, max_value=30), max_size=3),
            min_size=2,
            max_size=9,
        )
    )
    def build(self, deps: list[list[int]]) -> None:
        jobs = []
        for n, wanted in enumerate(deps, start=1):
            chosen = tuple(sorted({(d % (n - 1)) + 1 for d in wanted})) if n > 1 else ()
            jobs.append(_job(n, deps=chosen))
        self.lane = _Lane(jobs)

    def _pick(self, pick: int) -> UUID:
        ids = sorted(self.lane.jobs)
        return ids[pick % len(ids)]

    @rule(pick=st.integers(min_value=0, max_value=100))
    def bump(self, pick: int) -> None:
        self.lane.bump(self._pick(pick))

    @rule(pick=st.integers(min_value=0, max_value=100))
    def unbump(self, pick: int) -> None:
        self.lane.unbump(self._pick(pick))

    @rule(pick=st.integers(min_value=0, max_value=100))
    def finish(self, pick: int) -> None:
        """A dependency (or any job) finishing part-way through the sequence."""
        self.lane.finish(self._pick(pick))

    @rule(
        pick=st.integers(min_value=0, max_value=100),
        then=st.integers(min_value=0, max_value=100),
        state=st.booleans(),
    )
    def drift(self, pick: int, then: int, state: bool) -> None:
        """A job moved into a state or phase a newer vibey wrote; then the next request,
        a bump of any job (the drifted one would be refused, and so sweep nothing)."""
        if self.lane.drift(self._pick(pick), state=state):
            self.lane.bump(self._pick(then))

    @rule(
        pick=st.integers(min_value=0, max_value=100),
        state=st.sampled_from([JobState.CANCELLED, JobState.FAILED]),
    )
    def end(self, pick: int, state: JobState) -> None:
        """A job -- a named one included -- cancelled or failed with its dependencies
        unfinished. The next request, here a recorded no-op bump of the ended job itself,
        sweeps what the lane no longer derives; the invariants run after it."""
        job = self._pick(pick)
        if self.lane.end(job, state):
            self.lane.bump(job)

    @invariant()
    def the_lane_is_its_derivation(self) -> None:
        """Exactly the derivation, but for what no request may clear -- a member this vibey
        cannot write and what it needs -- which stays, and is named in `skipped`."""
        bumped, derived = self.lane.bumped(), self.lane.derived()
        assert derived <= bumped, f"derived but not in the lane: {derived - bumped}"
        assert bumped - derived <= self.lane.stuck(), f"orphans: {bumped - derived}"

    @invariant()
    def every_dependency_of_a_bumped_job_is_bumped(self) -> None:
        for job in self.lane.jobs.values():
            if job.bumped and _live(job):
                for dep in job.depends_on:
                    if _live(self.lane.jobs[dep]):
                        assert self.lane.jobs[dep].bumped, f"{job.id} bumped, {dep} not"

    @invariant()
    def unbumping_every_named_job_clears_the_lane(self) -> None:
        saved = dict(self.lane.jobs)
        progress = True
        while progress:
            progress = False
            for job in sorted(self.lane.jobs.values(), key=lambda j: j.id):
                if job.named and job.movable and self.lane.unbump(job.id) is not None:
                    progress = True
        left, stuck = self.lane.bumped(), self.lane.stuck()
        self.lane.jobs = saved
        assert left <= stuck, f"still bumped after every named job went back: {left - stuck}"


TestQueueMachine = QueueMachine.TestCase
TestQueueMachine.settings = settings(max_examples=150, stateful_step_count=30, deadline=None)


def test_a_planner_uses_the_claim_order_it_is_given() -> None:
    from vibey.domain.engine.services.queue_priority import QueuePriority

    order = QueuePriority.claim_order()
    assert BumpPlanner(order)._order is order
    assert UnbumpPlanner(order)._order is order


def test_claim_order_finishes_built_items_before_it_starts_new_ones() -> None:
    older = _job(1, after=-60)
    verify = replace(_job(2), kind="build.verify")
    integrate = replace(_job(3), kind="build.integrate")
    bumped = _job(4, bump_seq=1)

    ordered = ClaimOrder().sort([older, integrate, verify, bumped])

    assert [job.id for job in ordered] == [_id(4), _id(2), _id(3), _id(1)]
