# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One run at a time in a worktree, across both loops (#574)."""

import json
import stat
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import structlog

from tests.fakes.loops import InMemoryWorktreeFence
from vibey.infrastructure.engine.models.fence_holder import FenceHolder
from vibey.infrastructure.engine.models.fence_outcome import FenceOutcome
from vibey.infrastructure.engine.repositories.interfaces.worktree_fence_interface import (
    WorktreeFenceInterface,
)
from vibey.infrastructure.engine.repositories.worktree_fence import WorktreeFence

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


def _fence() -> WorktreeFence:
    return WorktreeFence(stale_after=timedelta(seconds=300), clock=_Clock())


def _holder(
    *,
    key: str | None = None,
    attempt: int = 0,
    run_dir: str | None = None,
    deadline: datetime = NOW + timedelta(hours=1),
    run_id: UUID | None = None,
    engine_id: str = "gptossloop",
) -> FenceHolder:
    return FenceHolder(
        run_id=run_id or uuid4(),
        key=key,
        attempt=attempt,
        loop_id="sovereignloop",
        engine_id=engine_id,
        instance="host-1",
        run_dir=run_dir,
        started_at=NOW,
        deadline_at=deadline,
    )


@pytest.fixture
def cwd(tmp_path: Path) -> Path:
    path = tmp_path / "wt"
    path.mkdir()
    return path


def test_first_run_acquires_and_writes_its_holder(cwd: Path) -> None:
    holder = _holder()

    decision = _fence().acquire(cwd, holder)

    assert (decision.outcome, decision.broke_stale) == (FenceOutcome.ACQUIRED, False)
    lock = cwd / ".vibey" / "run.lock"
    assert json.loads(lock.read_text())["run_id"] == str(holder.run_id)
    assert stat.S_IMODE(lock.stat().st_mode) == 0o600
    assert list((cwd / ".vibey").glob("*.tmp")) == []


def test_a_redelivery_of_the_holding_run_acquires_again(cwd: Path) -> None:
    fence, holder = _fence(), _holder()
    fence.acquire(cwd, holder)
    before = (cwd / ".vibey" / "run.lock").read_text()

    assert fence.acquire(cwd, holder).outcome is FenceOutcome.ACQUIRED
    assert (cwd / ".vibey" / "run.lock").read_text() == before


def test_an_attempt_below_the_high_water_is_superseded(cwd: Path) -> None:
    fence, second = _fence(), _holder(key="job-1", attempt=2)
    fence.acquire(cwd, second)
    fence.release(cwd, second.run_id)

    assert fence.acquire(cwd, _holder(key="job-1", attempt=1)).outcome is FenceOutcome.SUPERSEDED
    assert not (cwd / ".vibey" / "run.lock").exists()
    assert fence.high_water(cwd, "job-1") == 2
    assert fence.high_water(cwd, "other") is None


@pytest.mark.parametrize(
    ("engine_id", "pattern"),
    [("gptossloop", "control/inbox/*-stop.json"), ("claudeloop", "inbox/*-stop.cmd.json")],
)
def test_a_lower_attempt_is_stopped_through_its_inbox(
    cwd: Path, engine_id: str, pattern: str
) -> None:
    fence, run_dir = _fence(), cwd / ".run" / "r0"
    first = _holder(key="job-1", run_dir=str(run_dir), engine_id=engine_id)
    fence.acquire(cwd, first)

    decision = fence.acquire(cwd, _holder(key="job-1", attempt=1))

    assert decision.outcome is FenceOutcome.BUSY_SUPERSEDING
    assert decision.holder_run_id == first.run_id
    assert len(list(run_dir.glob(pattern))) == 1


def test_a_superseded_holder_without_a_run_dir_gets_no_inbox(cwd: Path) -> None:
    fence = _fence()
    fence.acquire(cwd, _holder(key="job-1"))

    decision = fence.acquire(cwd, _holder(key="job-1", attempt=1))

    assert decision.outcome is FenceOutcome.BUSY_SUPERSEDING
    assert list(cwd.rglob("*stop*")) == []


@pytest.mark.parametrize("engine_id", ["gptossloop", "no-such-engine"])
def test_a_tampered_holder_gets_no_stop(tmp_path: Path, cwd: Path, engine_id: str) -> None:
    fence, elsewhere = _fence(), tmp_path / "elsewhere"
    fence.acquire(cwd, _holder(key="job-1", run_dir=str(elsewhere), engine_id=engine_id))

    with structlog.testing.capture_logs() as logs:
        decision = fence.acquire(cwd, _holder(key="job-1", attempt=1))

    assert decision.outcome is FenceOutcome.BUSY_SUPERSEDING
    assert not elsewhere.exists()
    assert [e["event"] for e in logs] == ["worktree_supersede_stop_refused"]


def test_another_key_or_no_key_is_busy(cwd: Path) -> None:
    fence, first = _fence(), _holder(key="job-1")
    fence.acquire(cwd, first)

    for other in (_holder(key="job-2"), _holder()):
        decision = fence.acquire(cwd, other)
        assert (decision.outcome, decision.holder_run_id) == (FenceOutcome.BUSY, first.run_id)


def test_a_stale_lock_is_renamed_aside_and_acquired(cwd: Path) -> None:
    fence, old = _fence(), _holder(deadline=NOW - timedelta(hours=2))
    fence.acquire(cwd, old)

    with structlog.testing.capture_logs() as logs:
        decision = fence.acquire(cwd, _holder())

    assert (decision.outcome, decision.broke_stale) == (FenceOutcome.ACQUIRED, True)
    [aside] = (cwd / ".vibey").glob("run.lock.stale-*")
    assert json.loads(aside.read_text())["run_id"] == str(old.run_id)
    assert [(e["event"], e["holder_run_id"]) for e in logs] == [
        ("worktree_lock_stale_broken", str(old.run_id))
    ]


def test_a_lock_inside_the_stale_margin_stays_busy(cwd: Path) -> None:
    fence = _fence()
    fence.acquire(cwd, _holder(deadline=NOW - timedelta(seconds=100)))

    assert fence.acquire(cwd, _holder()).outcome is FenceOutcome.BUSY


def test_an_unreadable_lock_is_broken_as_stale(cwd: Path) -> None:
    (cwd / ".vibey").mkdir()
    (cwd / ".vibey" / "run.lock").write_text("garbage")

    with structlog.testing.capture_logs() as logs:
        decision = _fence().acquire(cwd, _holder())

    assert (decision.outcome, decision.broke_stale) == (FenceOutcome.ACQUIRED, True)
    [aside] = (cwd / ".vibey").glob("run.lock.stale-*")
    assert aside.read_text() == "garbage"
    assert logs[0]["holder_run_id"] is None


def test_release_unlinks_only_the_holders_own_lock(cwd: Path) -> None:
    fence, holder = _fence(), _holder()
    fence.acquire(cwd, holder)

    assert fence.release(cwd, uuid4()) is False
    assert (cwd / ".vibey" / "run.lock").exists()
    assert fence.release(cwd, holder.run_id) is True
    assert not (cwd / ".vibey" / "run.lock").exists()
    assert fence.release(cwd, holder.run_id) is False


def test_unreadable_marks_are_logged_and_read_as_empty(cwd: Path) -> None:
    fence, marks = _fence(), cwd / ".vibey" / "supersede.json"
    marks.parent.mkdir()
    for body in ("not json", '["x"]'):
        marks.write_text(body)
        with structlog.testing.capture_logs() as logs:
            assert fence.high_water(cwd, "job-1") is None
        assert [e["event"] for e in logs] == ["worktree_supersede_marks_unreadable"]

    fence.acquire(cwd, _holder(key="job-1", attempt=3))

    assert json.loads(marks.read_text()) == {"job-1": 3}


def test_two_threads_racing_acquire_get_exactly_one(tmp_path: Path) -> None:
    for round_number in range(20):
        place = tmp_path / f"wt{round_number}"
        place.mkdir()
        fence, barrier = _fence(), threading.Barrier(2)
        outcomes: list[FenceOutcome] = []

        def race(
            fence: WorktreeFence = fence,
            place: Path = place,
            barrier: threading.Barrier = barrier,
            outcomes: list[FenceOutcome] = outcomes,
        ) -> None:
            holder = _holder()
            barrier.wait()
            outcomes.append(fence.acquire(place, holder).outcome)

        threads = [threading.Thread(target=race) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [FenceOutcome.ACQUIRED, FenceOutcome.BUSY]


def test_fence_holder_refuses_a_negative_attempt_and_naive_times() -> None:
    with pytest.raises(ValueError, match="attempt"):
        _holder(attempt=-1)
    with pytest.raises(ValueError, match="timezone-aware"):
        _holder(deadline=datetime(2026, 9, 22))  # noqa: DTZ001


def test_the_fence_and_its_fake_satisfy_the_interface(cwd: Path) -> None:
    assert isinstance(_fence(), WorktreeFenceInterface)
    fake = InMemoryWorktreeFence()
    assert isinstance(fake, WorktreeFenceInterface)
    first = _holder(key="job-1", attempt=1)
    assert fake.acquire(cwd, first).outcome is FenceOutcome.ACQUIRED
    assert fake.acquire(cwd, first).outcome is FenceOutcome.ACQUIRED
    assert fake.acquire(cwd, _holder(key="job-1")).outcome is FenceOutcome.SUPERSEDED
    newer = fake.acquire(cwd, _holder(key="job-1", attempt=2))
    assert newer.outcome is FenceOutcome.BUSY_SUPERSEDING
    assert fake.stops == [first.run_id]
    assert fake.acquire(cwd, _holder(key="job-2")).outcome is FenceOutcome.BUSY
    assert fake.release(cwd, uuid4()) is False
    assert fake.release(cwd, first.run_id) is True
    assert fake.high_water(cwd, "job-1") == 2
