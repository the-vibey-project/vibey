# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey worker --all-projects` (#1189): one worker serves every project's queue."""

import asyncio
import os
import signal
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import UUID

import asyncpg
import pytest
from typer.testing import CliRunner

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job

pytestmark = pytest.mark.integration
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


@pytest.fixture(autouse=True)
async def _use_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    url = os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )
    monkeypatch.setenv("VIBEY_PG_URL", url)
    conn = await asyncpg.connect(BootstrapSupport.database_url())
    await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
    await conn.execute("CREATE SCHEMA IF NOT EXISTS public")
    await conn.close()


@pytest.fixture(autouse=True)
def _fast_engine_preflight() -> Iterator[None]:
    """The startup sweep would otherwise spawn real engine subprocesses."""
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1.0.0", auth_ok=True)),
    ):
        yield


@pytest.fixture()
def notifier() -> Iterator[AsyncMock]:
    """The LISTEN connection, mocked; its wait raises KeyboardInterrupt to end a
    continuous run once the worker goes idle."""
    with patch(
        "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier.PostgresJobReadyNotifier"
    ) as cls:
        mock = AsyncMock()
        mock.wait_for_job_ready = AsyncMock(side_effect=KeyboardInterrupt)
        cls.return_value = mock
        yield mock


def _seed(tmp_path: Path, names: tuple[str, ...], *, jobs: bool = True) -> list[UUID]:
    async def seed() -> list[UUID]:
        ids: list[UUID] = []
        async with BootstrapSupport.build_app() as resources:
            for name in names:
                repo = tmp_path / name
                repo.mkdir()
                p = await resources.projects.create(name, repo, max_cycles=1, config={})
                ids.append(p.project_id)
                if jobs:
                    await resources.jobs.enqueue(
                        EnqueueRequest(
                            project_id=p.project_id,
                            cycle=p.cycle,
                            phase=Phase.INTAKE,
                            kind="test.work",
                            idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "t", name),
                            requirement={},
                        )
                    )
        return ids

    return asyncio.run(seed())


def _states(project_ids: list[UUID]) -> dict[UUID, set[JobState]]:
    async def read() -> dict[UUID, set[JobState]]:
        async with BootstrapSupport.build_app() as resources:
            found: dict[UUID, set[JobState]] = {}
            for pid in project_ids:
                depth = await resources.jobs.queue_depth(pid)
                found[pid] = {
                    state for state, n in depth.items() if n and isinstance(state, JobState)
                }
            return found

    return asyncio.run(read())


@pytest.mark.parametrize(
    "extra", [["--project", "00000000-0000-0000-0000-000000000001"], ["--wait-for-project", "1"]]
)
def test_all_projects_refuses_a_single_project_flag(extra: list[str]) -> None:
    res = runner.invoke(Main.app, ["worker", "--all-projects", *extra])
    assert res.exit_code == 2
    assert "--all-projects serves every project" in res.output


def test_all_projects_with_nothing_queued_waits_instead_of_exiting(
    notifier: AsyncMock,
) -> None:
    """No project at all is not an error for a worker that serves whatever arrives: the
    single-project worker's `no projects found` exit is exactly the restart loop a
    supervised worker must not fall into."""
    res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])
    assert res.exit_code == 0, res.output
    assert "worker started: all projects" in res.output
    assert "no ready job" in res.output
    assert "no projects found" not in res.output


def test_all_projects_serves_the_next_job_whichever_project_holds_it(tmp_path: Path) -> None:
    with patch(
        "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier.PostgresJobReadyNotifier"
    ) as cls:
        cls.return_value = AsyncMock()
        first, second = _seed(tmp_path, ("alpha", "beta"))
        res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])
        assert res.exit_code == 0, res.output
        assert "processed one job" in res.output
        res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])
        assert res.exit_code == 0, res.output
        assert "processed one job" in res.output

    assert "serving project=alpha" in res.output or "serving project=beta" in res.output
    # Both projects' jobs were claimed and settled (the kind has no handler, so each
    # burned an attempt and went back to ready with a backoff -- nothing is left leased).
    states = _states([first, second])
    assert all(JobState.LEASED not in found for found in states.values())


def test_all_projects_continuous_idles_on_any_projects_notification(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    (only,) = _seed(tmp_path, ("gamma",))
    with patch(
        "vibey.application.engine.services.queue_reaper.QueueReaper.run_if_due", new=AsyncMock()
    ) as reaper:
        res = runner.invoke(Main.app, ["worker", "--all-projects"])

    assert "processed one job" in res.output
    # Woken by any project, not one.
    assert notifier.wait_for_job_ready.await_args.args == (None,)
    # The fleet-wide reaper pass runs, labelled with the project last served.
    reaper.assert_awaited_with(only)


def test_all_projects_sweeps_every_projects_gates_not_the_last_one_served(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    """The reap's project id only labels a pass over everything; the gate sweep's scope
    filters. Scoped to the project last served, an all-projects worker would remind the
    gates of one project and leave every other project's waiting unannounced."""
    _seed(tmp_path, ("kappa",))
    with patch(
        "vibey.application.engine.services.gate_reminder.GateReminder.run_if_due", new=AsyncMock()
    ) as reminder:
        runner.invoke(Main.app, ["worker", "--all-projects"])
    reminder.assert_awaited_with(None)


def test_a_failing_gate_sweep_is_reported_under_all_projects(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    _seed(tmp_path, ("lambda",))
    with patch(
        "vibey.application.engine.services.gate_reminder.GateReminder.run_if_due",
        new=AsyncMock(side_effect=RuntimeError("no gates table")),
    ):
        res = runner.invoke(Main.app, ["worker", "--all-projects"])
    assert "gate reminders failed: no gates table" in res.output


def test_all_projects_skips_the_queue_reap_until_it_has_served_a_project(
    notifier: AsyncMock,
) -> None:
    with patch(
        "vibey.application.engine.services.queue_reaper.QueueReaper.run_if_due", new=AsyncMock()
    ) as reaper:
        runner.invoke(Main.app, ["worker", "--all-projects"])
    reaper.assert_not_awaited()
    notifier.wait_for_job_ready.assert_awaited()


def test_a_failing_queue_reap_is_reported_under_all_projects(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    _seed(tmp_path, ("delta",))
    with patch(
        "vibey.application.engine.services.queue_reaper.QueueReaper.run_if_due",
        new=AsyncMock(side_effect=RuntimeError("the broker went away")),
    ):
        res = runner.invoke(Main.app, ["worker", "--all-projects"])
    assert "queue reap failed: the broker went away" in res.output


def test_a_project_it_cannot_serve_is_refused_and_its_jobs_stay_queued(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The single-project worker exits 2 on an --engines list matching none of its
    engines. Serving every project, the same refusal leaves that project's work queued
    for a worker that can take it, and the worker itself keeps running."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    (project_id,) = _seed(tmp_path, ("epsilon",))
    with patch(
        "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier.PostgresJobReadyNotifier"
    ) as cls:
        cls.return_value = AsyncMock()
        res = runner.invoke(
            Main.app, ["worker", "--all-projects", "--once", "--engines", "qwenloop"]
        )

    assert res.exit_code == 0, res.output
    assert "project epsilon refused: its jobs stay queued" in res.output
    assert "no ready job" in res.output
    assert _states([project_id])[project_id] == {JobState.READY}


def test_a_project_with_a_malformed_config_is_refused_with_its_reason(tmp_path: Path) -> None:
    (project_id,) = _seed(tmp_path, ("iota",))

    async def break_config() -> None:
        conn = await asyncpg.connect(BootstrapSupport.database_url())
        try:
            await conn.execute(
                """UPDATE project SET config = '{"engine_environment": 3}'::jsonb WHERE id = $1""",
                project_id,
            )
        finally:
            await conn.close()

    asyncio.run(break_config())
    with patch(
        "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier.PostgresJobReadyNotifier"
    ) as cls:
        cls.return_value = AsyncMock()
        res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])

    assert res.exit_code == 0, res.output
    assert "project iota refused (engine_environment project config must be an object)" in (
        res.output
    )
    assert _states([project_id])[project_id] == {JobState.READY}


def test_a_project_gone_between_listing_and_lookup_is_passed_over(tmp_path: Path) -> None:
    _seed(tmp_path, ("zeta",))
    with (
        patch(
            "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier.PostgresJobReadyNotifier"
        ) as cls,
        patch(
            "vibey.infrastructure.engine.repositories.postgres_project_repository.PostgresProjectRepository.get",
            new=AsyncMock(return_value=None),
        ),
    ):
        cls.return_value = AsyncMock()
        res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_all_projects_parallel_loops_share_one_worker(tmp_path: Path, notifier: AsyncMock) -> None:
    """Two loops end by draining on SIGTERM, not by the fixture's KeyboardInterrupt:
    raised inside one of two tasks, that escapes the event loop mid-flight, and on
    main it left asyncio.run's shutdown waiting on the other loop for 300s (#1255)."""
    _seed(tmp_path, ("eta", "theta"))

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(0.1)

    notifier.wait_for_job_ready.side_effect = sigterm
    with patch("os.cpu_count", return_value=4):
        res = runner.invoke(Main.app, ["worker", "--all-projects", "-j", "2"])
    assert res.exit_code == 0, res.output
    assert "worker started: all projects" in res.output
    assert "parallelism=2" in res.output
    assert "draining on SIGTERM" in res.output


def test_a_failing_loop_stops_its_siblings_before_the_worker_closes_anything(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    """One loop raising must not leave the other running under a closing notifier
    and pool (#1255). The sibling is cancelled while the notifier is still open."""
    _seed(tmp_path, ("eta", "theta"), jobs=False)
    order: list[str] = []
    calls = {"run": 0}
    sibling_waiting: list[asyncio.Event] = []

    async def run_once(self: object, *_args: object) -> bool:
        calls["run"] += 1
        if calls["run"] == 1:
            # Fail only once the other loop is parked in its idle wait.
            while not sibling_waiting:
                await asyncio.sleep(0)
            await sibling_waiting[0].wait()
            raise RuntimeError("loop 0 broke")
        return False

    async def idle(*_args: object, **_kwargs: object) -> None:
        if not sibling_waiting:
            sibling_waiting.append(asyncio.Event())
        sibling_waiting[0].set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            order.append("sibling cancelled")
            raise

    async def close() -> None:
        order.append("notifier closed")

    notifier.wait_for_job_ready.side_effect = idle
    notifier.close.side_effect = close
    with (
        patch("os.cpu_count", return_value=4),
        patch(
            "vibey.application.engine.services.multi_project_worker.MultiProjectWorker.run_once",
            new=run_once,
        ),
    ):
        res = runner.invoke(Main.app, ["worker", "--all-projects", "-j", "2"])

    assert isinstance(res.exception, RuntimeError), res.output
    assert order == ["sibling cancelled", "notifier closed"]


def test_the_worker_sweeps_loop_snapshots_with_every_project_before_it_starts(
    tmp_path: Path, notifier: AsyncMock
) -> None:
    """SP-LOOPS Phase 4, R10 and review finding 2: the start-up sweep reads every registered
    project, so each project's `[engines] max_run_minutes` can count, and it runs once, before
    the worker says it started and so before anything is claimed."""
    import typer

    from vibey.cli.engine.controllers.main import Main

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            repo = tmp_path / "long"
            repo.mkdir()
            config = {"engines": {"max_run_minutes": 2880}}
            await resources.projects.create("long", repo, max_cycles=1, config=config)

    asyncio.run(seed())
    seen: list[list[object]] = []

    async def sweep(logger: object, projects: Any) -> None:
        seen.append([record.config for record in await projects.list_all()])
        typer.echo("swept loop snapshots")

    def sessions(logger: object) -> None:
        typer.echo("swept session registry")

    with (
        patch.object(Main, "_sweep_loop_snapshots", new=sweep),
        patch.object(Main, "_sweep_session_registry", new=sessions),
    ):
        res = runner.invoke(Main.app, ["worker", "--all-projects", "--once"])

    assert res.exit_code == 0, res.output
    assert seen == [[{"engines": {"max_run_minutes": 2880}}]]
    assert res.output.index("swept loop snapshots") < res.output.index("worker started")
    # SP-LOOPS Phase 6, Task 7: and the session principals those runs never revoked, once.
    assert res.output.count("swept session registry") == 1
    assert res.output.index("swept session registry") < res.output.index("worker started")
