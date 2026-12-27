# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`FakeJobRepository` recovers leased jobs as the PostgreSQL repository does (#770)."""

from datetime import timedelta
from uuid import uuid4

from tests.fakes import FakeJobRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase


async def test_the_fake_recovers_like_the_repository() -> None:
    repo = FakeJobRepository()
    a, b = uuid4(), uuid4()
    for project, key in ((a, "a1"), (a, "a2"), (b, "b1")):
        await repo.enqueue(
            EnqueueRequest(
                project_id=project,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=key,
                payload={},
            )
        )
    for owner, project in (("w1", a), ("w2", a), ("w3", b)):
        leased = await repo.claim(project, owner=owner, lease=timedelta(seconds=30))
        assert leased is not None
        await repo.assign_engine(leased.id, owner=owner, engine_id=EngineId.CLAUDELOOP)

    assert await repo.count_leased(None) == 3
    assert await repo.count_leased(a) == 2
    assert await repo.recover_leased(a) == 2
    assert await repo.count_leased(None) == 1
    assert await repo.recover_leased(None) == 1
    assert await repo.recover_leased(None) == 0

    jobs = [*await repo.list_for_cycle(a, cycle=1, kind="build.implement")]
    jobs += await repo.list_for_cycle(b, cycle=1, kind="build.implement")
    assert {(j.state, j.lease_owner, j.lease_expires_at, j.assigned_engine) for j in jobs} == {
        (JobState.READY, None, None, None)
    }
    assert "recover_leased" in repo.calls
