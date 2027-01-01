# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey worker --all-projects` (#1189): one worker serves every project's queue.

The app is the in-memory one, handed to the CLI through its composition; the wakeup, the
housekeeping passes and the engines' preflight are the doubles below."""

import asyncio
import dataclasses
import os
import signal
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.cli import FailingHousekeeping, ScriptedPreflights
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


class _Wakeup:
    """The job-ready wakeup, opener and notifier at once. Its wait raises KeyboardInterrupt,
    to end a continuous run once the worker goes idle, unless `on_wait` says otherwise."""

    def __init__(self) -> None:
        self.waits: list[UUID | None] = []
        self.on_wait: Callable[[], Awaitable[None]] | None = None
        self.on_close: Callable[[], None] = lambda: None

    async def open(self) -> "_Wakeup":
        return self

    async def close(self, notifier: object) -> None:
        self.on_close()

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        self.waits.append(project_id)
        if self.on_wait is None:
            raise KeyboardInterrupt
        await self.on_wait()
        return True


class _Housekeeping:
    """A queue reaper or gate reminder that records the scope of each pass."""

    def __init__(self) -> None:
        self.scopes: list[tuple[object, ...]] = []

    async def run_if_due(self, *scope: object) -> None:
        self.scopes.append(scope)


class _Proxy:
    """The real store, with the calls named in `overrides` answered by the test."""

    def __init__(self, inner: object, **overrides: object) -> None:
        self._inner = inner
        self.__dict__.update(overrides)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class _Worker:
    """One in-memory vibey and the `vibey worker` command composed over it."""

    def __init__(self) -> None:
        self.app = InMemoryApp()
        self.wakeup = _Wakeup()
        self.replaced: dict[str, Callable[[AppResources], object]] = {}

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with self.app.open_app() as resources:
            swapped: dict[str, Any] = {k: make(resources) for k, make in self.replaced.items()}
            yield dataclasses.replace(resources, wakeup=self.wakeup, **swapped)

    def invoke(self, *args: str) -> Any:
        composition = CliComposition(
            open_app=self.open_app,
            engine_adapter=ScriptedPreflights().wrap,
            cpu_count=lambda: 4,
        )
        return runner.invoke(Main.app, ["worker", *args], obj=composition)


@pytest.fixture()
def worker() -> _Worker:
    return _Worker()


def _seed(
    worker: _Worker,
    tmp_path: Path,
    names: tuple[str, ...],
    *,
    jobs: bool = True,
    config: dict[str, object] | None = None,
) -> list[UUID]:
    async def seed() -> list[UUID]:
        ids: list[UUID] = []
        async with worker.app.open_app() as resources:
            for name in names:
                repo = tmp_path / name
                repo.mkdir()
                p = await resources.projects.create(
                    name, repo, max_cycles=1, config=dict(config or {})
                )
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


def _states(worker: _Worker, project_ids: list[UUID]) -> dict[UUID, set[JobState]]:
    async def read() -> dict[UUID, set[JobState]]:
        async with worker.app.open_app() as resources:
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


def test_all_projects_with_nothing_queued_waits_instead_of_exiting(worker: _Worker) -> None:
    """No project at all is not an error for a worker that serves whatever arrives: the
    single-project worker's `no projects found` exit is exactly the restart loop a
    supervised worker must not fall into."""
    res = worker.invoke("--all-projects", "--once")
    assert res.exit_code == 0, res.output
    assert "worker started: all projects" in res.output
    assert "no ready job" in res.output
    assert "no projects found" not in res.output


def test_all_projects_serves_the_next_job_whichever_project_holds_it(
    worker: _Worker, tmp_path: Path
) -> None:
    first, second = _seed(worker, tmp_path, ("alpha", "beta"))
    res = worker.invoke("--all-projects", "--once")
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output
    res = worker.invoke("--all-projects", "--once")
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output

    assert "serving project=alpha" in res.output or "serving project=beta" in res.output
    # Both projects' jobs were claimed and settled (the kind has no handler, so each
    # burned an attempt and went back to ready with a backoff -- nothing is left leased).
    states = _states(worker, [first, second])
    assert all(JobState.LEASED not in found for found in states.values())


def test_all_projects_continuous_idles_on_any_projects_notification(
    worker: _Worker, tmp_path: Path
) -> None:
    (only,) = _seed(worker, tmp_path, ("gamma",))
    reaper = _Housekeeping()
    worker.replaced["queue_reaper"] = lambda _: reaper

    res = worker.invoke("--all-projects")

    assert "processed one job" in res.output
    # Woken by any project, not one.
    assert worker.wakeup.waits[-1] is None
    # The fleet-wide reaper pass runs, labelled with the project last served.
    assert reaper.scopes[-1] == (only,)


def test_all_projects_sweeps_every_projects_gates_not_the_last_one_served(
    worker: _Worker, tmp_path: Path
) -> None:
    """The reap's project id only labels a pass over everything; the gate sweep's scope
    filters. Scoped to the project last served, an all-projects worker would remind the
    gates of one project and leave every other project's waiting unannounced."""
    _seed(worker, tmp_path, ("kappa",))
    reminder = _Housekeeping()
    worker.replaced["gate_reminder"] = lambda _: reminder

    worker.invoke("--all-projects")

    assert reminder.scopes[-1] == (None,)


def test_a_failing_gate_sweep_is_reported_under_all_projects(
    worker: _Worker, tmp_path: Path
) -> None:
    _seed(worker, tmp_path, ("lambda",))
    worker.replaced["gate_reminder"] = lambda _: FailingHousekeeping("no gates table")

    res = worker.invoke("--all-projects")

    assert "gate reminders failed: no gates table" in res.output


def test_all_projects_skips_the_queue_reap_until_it_has_served_a_project(worker: _Worker) -> None:
    reaper = _Housekeeping()
    worker.replaced["queue_reaper"] = lambda _: reaper

    worker.invoke("--all-projects")

    assert reaper.scopes == []
    assert worker.wakeup.waits


def test_a_failing_queue_reap_is_reported_under_all_projects(
    worker: _Worker, tmp_path: Path
) -> None:
    _seed(worker, tmp_path, ("delta",))
    worker.replaced["queue_reaper"] = lambda _: FailingHousekeeping("the broker went away")

    res = worker.invoke("--all-projects")

    assert "queue reap failed: the broker went away" in res.output


def test_a_project_it_cannot_serve_is_refused_and_its_jobs_stay_queued(
    worker: _Worker, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The single-project worker exits 2 on an --engines list matching none of its
    engines. Serving every project, the same refusal leaves that project's work queued
    for a worker that can take it, and the worker itself keeps running."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    (project_id,) = _seed(worker, tmp_path, ("epsilon",))

    res = worker.invoke("--all-projects", "--once", "--engines", "qwenloop")

    assert res.exit_code == 0, res.output
    assert "project epsilon refused: its jobs stay queued" in res.output
    assert "no ready job" in res.output
    assert _states(worker, [project_id])[project_id] == {JobState.READY}


def test_a_project_with_a_malformed_config_is_refused_with_its_reason(
    worker: _Worker, tmp_path: Path
) -> None:
    (project_id,) = _seed(worker, tmp_path, ("iota",), config={"engine_environment": 3})

    res = worker.invoke("--all-projects", "--once")

    assert res.exit_code == 0, res.output
    assert "project iota refused (engine_environment project config must be an object)" in (
        res.output
    )
    assert _states(worker, [project_id])[project_id] == {JobState.READY}


def test_a_project_gone_between_listing_and_lookup_is_passed_over(
    worker: _Worker, tmp_path: Path
) -> None:
    _seed(worker, tmp_path, ("zeta",))

    async def gone(*_: object) -> None:
        return None

    worker.replaced["projects"] = lambda resources: _Proxy(resources.projects, get=gone)

    res = worker.invoke("--all-projects", "--once")

    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_all_projects_parallel_loops_share_one_worker(worker: _Worker, tmp_path: Path) -> None:
    """Two loops end by draining on SIGTERM, not by the wakeup's KeyboardInterrupt:
    raised inside one of two tasks, that escapes the event loop mid-flight, and on
    main it left asyncio.run's shutdown waiting on the other loop for 300s (#1255)."""
    _seed(worker, tmp_path, ("eta", "theta"))

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(0.1)

    worker.wakeup.on_wait = sigterm
    res = worker.invoke("--all-projects", "-j", "2")
    assert res.exit_code == 0, res.output
    assert "worker started: all projects" in res.output
    assert "parallelism=2" in res.output
    assert "draining on SIGTERM" in res.output


def test_a_failing_loop_stops_its_siblings_before_the_worker_closes_anything(
    worker: _Worker, tmp_path: Path
) -> None:
    """One loop raising must not leave the other running under a closing notifier
    and pool (#1255). The sibling is cancelled while the notifier is still open."""
    _seed(worker, tmp_path, ("eta", "theta"), jobs=False)
    order: list[str] = []
    calls = {"claim": 0}
    sibling_waiting: list[asyncio.Event] = []

    async def claimable(*_args: object) -> list[UUID]:
        calls["claim"] += 1
        if calls["claim"] == 1:
            # Fail only once the other loop is parked in its idle wait.
            while not sibling_waiting:
                await asyncio.sleep(0)
            await sibling_waiting[0].wait()
            raise RuntimeError("loop 0 broke")
        return []

    async def idle() -> None:
        if not sibling_waiting:
            sibling_waiting.append(asyncio.Event())
        sibling_waiting[0].set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            order.append("sibling cancelled")
            raise

    worker.replaced["jobs"] = lambda resources: _Proxy(resources.jobs, claimable_projects=claimable)
    worker.wakeup.on_wait = idle
    worker.wakeup.on_close = lambda: order.append("notifier closed")

    res = worker.invoke("--all-projects", "-j", "2")

    assert isinstance(res.exception, RuntimeError), res.output
    assert order == ["sibling cancelled", "notifier closed"]


def test_the_worker_sweeps_loop_snapshots_with_every_project_before_it_starts(
    worker: _Worker, tmp_path: Path
) -> None:
    """SP-LOOPS Phase 4, R10 and review finding 2: the start-up sweep reads every registered
    project, so each project's `[engines] max_run_minutes` can count, and it runs once, before
    the worker says it started and so before anything is claimed."""
    import typer

    config = {"engines": {"max_run_minutes": 2880}}
    _seed(worker, tmp_path, ("long",), jobs=False, config=config)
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
        res = worker.invoke("--all-projects", "--once")

    assert res.exit_code == 0, res.output
    assert seen == [[{"engines": {"max_run_minutes": 2880}}]]
    assert res.output.index("swept loop snapshots") < res.output.index("worker started")
    # SP-LOOPS Phase 6, Task 7: and the session principals those runs never revoked, once.
    assert res.output.count("swept session registry") == 1
    assert res.output.index("swept session registry") < res.output.index("worker started")


@pytest.mark.parametrize(
    ("config", "said"),
    [
        ({}, "asked for 3, running 2: two lanes per engine"),
        ({"phases": {"build": {"parallelism": 3}}}, "parallelism=3"),
        (
            {"phases": {"build": {"parallelism": 1}}},
            "asked for 3, running 1: [phases.build] parallelism = 1",
        ),
    ],
)
def test_a_worker_says_when_it_runs_fewer_lanes_than_asked(
    worker: _Worker, tmp_path: Path, config: dict[str, object], said: str
) -> None:
    _seed(worker, tmp_path, ("iota",), jobs=False, config=config)

    res = worker.invoke("--engines", "claudeloop", "-j", "3", "--once")

    assert res.exit_code == 0, res.output
    assert said in res.output


def test_a_worker_for_every_project_says_the_cpu_limit(worker: _Worker, tmp_path: Path) -> None:
    _seed(worker, tmp_path, ("kappa",), jobs=False)

    res = worker.invoke("--all-projects", "-j", "6", "--once")

    assert res.exit_code == 0, res.output
    assert "asked for 6, running 4: this machine has 4 CPUs" in res.output
