# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a `build.verify` job still has anything to judge: one live verify per item."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.verify_standing import VerifyStanding
from vibey.domain.engine.models.job_state import JobState

T0 = datetime(2026, 12, 30, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return T0


def _make(
    project: UUID,
    kind: str,
    *,
    minute: int,
    state: JobState = JobState.READY,
    item: str = "item-1",
    payload: dict[str, object] | None = None,
) -> JobRecord:
    at = T0 + timedelta(minutes=minute)
    return replace(
        make_job(project, kind=kind, state=state),
        work_item_id=item,
        payload=payload or {},
        created_at=at,
    )


def _standing(*jobs: JobRecord) -> VerifyStanding:
    return VerifyStanding(FakeJobRepository(list(jobs)), _Clock(), timedelta(seconds=30))


async def test_a_lone_verify_judges_its_item() -> None:
    project = uuid4()
    job = _make(project, "build.verify", minute=0, state=JobState.LEASED)

    assert await _standing(job).outcome(job) is None


async def test_an_item_already_integrated_since_this_verify_was_queued_is_a_no_op() -> None:
    project = uuid4()
    job = _make(project, "build.verify", minute=0)
    integrate = _make(project, "build.integrate", minute=5, state=JobState.SUCCEEDED)

    outcome = await _standing(job, integrate).outcome(job)

    assert outcome == Success(
        {"work_item_id": "item-1", "superseded": "the item is already integrated"}
    )


async def test_an_integration_older_than_this_verify_does_not_cover_it() -> None:
    """An ultra pass integrates, then the next pass queues a new verify to judge."""
    project = uuid4()
    earlier = _make(project, "build.integrate", minute=0, state=JobState.SUCCEEDED)
    job = _make(project, "build.verify", minute=5)

    assert await _standing(earlier, job).outcome(job) is None


async def test_an_unfinished_integration_covers_nothing() -> None:
    project = uuid4()
    job = _make(project, "build.verify", minute=0)
    integrate = _make(project, "build.integrate", minute=5, state=JobState.FAILED)

    assert await _standing(job, integrate).outcome(job) is None


@pytest.mark.parametrize("state", [JobState.READY, JobState.LEASED, JobState.AWAITING_HUMAN])
async def test_an_older_verify_waits_for_the_newer_one(state: JobState) -> None:
    project = uuid4()
    older = _make(project, "build.verify", minute=0)
    newer = _make(project, "build.verify", minute=5, state=state)

    outcome = await _standing(older, newer).outcome(older)

    assert isinstance(outcome, Defer)
    assert outcome.waiting and not outcome.capacity
    assert outcome.retry_at == T0 + timedelta(seconds=30)
    assert "newer verification" in outcome.detail
    assert await _standing(older, newer).outcome(newer) is None


async def test_an_older_verify_is_done_once_the_newer_one_passed() -> None:
    project = uuid4()
    older = _make(project, "build.verify", minute=0)
    newer = _make(project, "build.verify", minute=5, state=JobState.SUCCEEDED)

    assert await _standing(older, newer).outcome(older) == Success(
        {"work_item_id": "item-1", "superseded": "a newer verification passed"}
    )


@pytest.mark.parametrize("state", [JobState.FAILED, JobState.CANCELLED])
async def test_a_newer_verify_that_died_leaves_the_older_one_to_judge(state: JobState) -> None:
    project = uuid4()
    older = _make(project, "build.verify", minute=0)
    newer = _make(project, "build.verify", minute=5, state=state)

    assert await _standing(older, newer).outcome(older) is None


@pytest.mark.parametrize("state", [JobState.READY, JobState.LEASED, JobState.AWAITING_HUMAN])
async def test_no_verify_judges_an_item_while_its_repair_is_live(state: JobState) -> None:
    project = uuid4()
    job = _make(project, "build.verify", minute=0)
    repair = _make(
        project,
        "build.implement",
        minute=1,
        state=state,
        payload={"repair_finding_id": "f_verify_item-1_abc"},
    )

    outcome = await _standing(job, repair).outcome(job)

    assert isinstance(outcome, Defer)
    assert outcome.waiting
    assert "repair" in outcome.detail


async def test_a_finished_repair_a_first_build_or_another_items_repair_holds_nothing() -> None:
    project = uuid4()
    job = _make(project, "build.verify", minute=0)
    finished = _make(
        project,
        "build.implement",
        minute=1,
        state=JobState.SUCCEEDED,
        payload={"repair_finding_id": "f"},
    )
    first_build = _make(project, "build.implement", minute=1)
    elsewhere = _make(
        project, "build.implement", minute=1, item="item-2", payload={"repair_finding_id": "g"}
    )

    assert await _standing(job, finished, first_build, elsewhere).outcome(job) is None
