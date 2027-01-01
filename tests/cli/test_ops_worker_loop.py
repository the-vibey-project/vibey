# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker, recover and cloud command tests, on the in-memory app (#426, #429)."""

import asyncio
import dataclasses
import json
import os
import signal
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.cli import (
    FailingHousekeeping,
    FailingReapJobs,
    FakeSigtermLatch,
    FakeWorkerStopper,
    InstantSleep,
    ScriptedPreflights,
    ScriptedSweep,
)
from tests.fakes.cloud_cli import ScriptedCloudCli
from tests.fakes.queue import (
    InMemoryJobReadyNotifier,
    InMemoryJobWakeupOpener,
    RecordingQueueConsumerControl,
)
from vibey.application.engine.contracts.auto_answered_gate import AutoAnsweredGate
from vibey.application.engine.contracts.design_auto_accept_report import DesignAutoAcceptReport
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.gate_auto_answer_report import GateAutoAnswerReport
from vibey.application.engine.contracts.startup_preflight_report import StartupPreflightReport
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.az_cli_client_adapter import AzCliClientAdapter
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.open_stack_cli_adapter import OpenStackCliAdapter

# Typer force-enables rich styling whenever GITHUB_ACTIONS is set, which would put escape
# codes inside option names; disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


_DECLARED_CREDENTIALS = [
    (EngineId.CODEXLOOP, "OPENROUTER_API_KEY"),
    (EngineId.CLAUDELOOP, "GOOGLE_APPLICATION_CREDENTIALS"),
]


@pytest.fixture
def app() -> InMemoryApp:
    return InMemoryApp()


async def _interrupted() -> None:
    raise KeyboardInterrupt


class _ScriptedWakeup(InMemoryJobReadyNotifier):
    """Answers every wait at once, after running what the test wants to happen during it."""

    def __init__(self, on_wait: Callable[[], Awaitable[None]] | None) -> None:
        super().__init__()
        self._on_wait = on_wait
        self.waited = 0

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        self.waited += 1
        if self._on_wait is not None:
            await self._on_wait()
        return True


class _ComposedWithFakeWakeup:
    """The in-memory app with the job-ready wakeup replaced by one the test scripts."""

    def __init__(
        self,
        app: InMemoryApp,
        on_wait: Callable[[], Awaitable[None]] | None = None,
        **collaborators: Any,
    ) -> None:
        self._app = app
        self.apps = 0
        self.notifier = _ScriptedWakeup(on_wait)
        self.wakeup = InMemoryJobWakeupOpener(self.notifier)
        # The startup preflight sweep would otherwise run real engine doctors.
        collaborators.setdefault("engine_adapter", ScriptedPreflights().wrap)
        self.composition = CliComposition(open_app=self.open_app, **collaborators)

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with self._app.open_app() as resources:
            self.apps += 1
            yield dataclasses.replace(resources, wakeup=self.wakeup)


class _FailingHousekeeping(_ComposedWithFakeWakeup):
    """Every one of the drive loop's housekeeping calls fails."""

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with super().open_app() as resources:
            yield dataclasses.replace(
                resources,
                jobs=FailingReapJobs(resources.jobs, "a bad lease row"),  # type: ignore[arg-type]
                queue_reaper=FailingHousekeeping("the broker went away"),  # type: ignore[arg-type]
                gate_reminder=FailingHousekeeping("the ledger went away"),  # type: ignore[arg-type]
                gate_timeouts=FailingHousekeeping("the gates went away"),  # type: ignore[arg-type]
                ledger_rotation=FailingHousekeeping("the window went away"),  # type: ignore[arg-type]
            )


class _NothingToSweep:
    """The startup sweep with nothing to report: these tests are about the cloud client."""

    async def run(
        self, *, project_id: UUID, adapters: Mapping[EngineId, EngineAdapterInterface]
    ) -> StartupPreflightReport:
        return StartupPreflightReport(
            ineligible_engines=(),
            feasibility=FeasibilityAssessment(
                status="feasible",
                blocked_at=None,
                first_repair=None,
                confidence=1.0,
                required=0,
                required_measured=0,
            ),
        )


class _CloudWorker(_ComposedWithFakeWakeup):
    """The fake wakeup, a sweep with nothing to probe, and a scripted cloud CLI."""

    def __init__(
        self,
        app: InMemoryApp,
        answers: Mapping[str, CommandResult | BaseException] | None = None,
    ) -> None:
        cli = ScriptedCloudCli(answers)
        super().__init__(app, cloud_clients=CloudClientSelector(executor=cli))
        self.cli = cli

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with super().open_app() as resources:
            yield dataclasses.replace(resources, conductor_preflight=_NothingToSweep())


class _ComposedWithoutMeasurements(_ComposedWithFakeWakeup):
    """Resources built with no measurement port, as a bare `AppResources` is."""

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with super().open_app() as resources:
            yield dataclasses.replace(resources, measurements=None)


def test_worker_once_no_job(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("empty-worker", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_worker_ignore_sabbath_says_so_and_runs_through_the_window(
    app: InMemoryApp, tmp_path: Path
) -> None:
    from vibey.cli.engine.services.sabbath_command import SabbathCommand
    from vibey.domain.gh.services.rest_window import RestWindow

    window = RestWindow(
        datetime(2026, 9, 25, 23, 23, tzinfo=UTC),
        datetime(2026, 9, 26, 23, 22, tzinfo=UTC),
        True,
        "computed sundown",
    )

    class _RestingGate:
        def hold(self) -> RestWindow:
            return window

        def describe(self) -> list[str]:
            return ["sabbath: enabled"]

        def location_resolved(self) -> bool:
            return True

    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("ignore-sabbath", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup(app, sabbath=SabbathCommand(lambda: _RestingGate()))
    res = runner.invoke(Main.app, ["worker", "--once", "--ignore-sabbath"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "--ignore-sabbath given" in res.output
    assert window.resumes.isoformat() in res.output


def _run_worker_with_auto_answer(
    app: InMemoryApp, tmp_path: Path, sweep: ScriptedSweep, *args: str
) -> Result:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("auto-answer", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(app, _interrupted, gate_auto_answer_sweep=sweep)
    result = runner.invoke(Main.app, ["worker", "--auto-answer", *args], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    return result


def test_worker_auto_answer_says_what_it_answered_and_when_its_limit_is_used(
    app: InMemoryApp,
    tmp_path: Path,
) -> None:

    gate_id = uuid4()
    report = GateAutoAnswerReport(
        project_id=None,
        answered=(
            AutoAnsweredGate(
                project_id=uuid4(),
                gate_id=gate_id,
                gate_kind="escalation_exhausted",
                answer={"max_attempts": 10},
                waited_seconds=1.0,
            ),
        ),
        limit_reached=True,
    )
    sweep = ScriptedSweep(report)

    res = _run_worker_with_auto_answer(app, tmp_path, sweep, "--auto-answer-limit", "3")

    assert "auto-answer: on, up to 3 answers" in res.output
    assert f"auto-answer: answered escalation_exhausted gate {gate_id}" in res.output
    assert "the limit of 3 answers is used up" in res.output
    assert sweep.scopes


def test_worker_auto_answer_that_fails_is_reported_and_the_worker_keeps_going(
    app: InMemoryApp,
    tmp_path: Path,
) -> None:
    sweep = ScriptedSweep(RuntimeError("the gates went away"))
    res = _run_worker_with_auto_answer(app, tmp_path, sweep)
    assert "gate auto-answers failed: the gates went away" in res.output


def test_worker_says_where_web_search_reaches_at_startup(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("web-search-line", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup(app)
    configured = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARXNG_URL": "http://127.0.0.1:8081", "BRAVE_SEARCH_API_KEY": "fake-w"},
        obj=wired.composition,
    )
    plain = runner.invoke(
        Main.app, ["worker", "--once"], env={"VIBEY_SEARXNG_URL": ""}, obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 2
    assert (
        "web search: the local SearXNG at http://127.0.0.1:8081 first, for DESIGN research and"
        " the hub; engine sessions search only through the hub" in configured.output
    )
    assert "Brave backup configured via BRAVE_SEARCH_API_KEY" in configured.output
    assert "fake-w" not in configured.output
    assert "web search: the local SearXNG at http://127.0.0.1:28180 first" in plain.output
    assert "no Brave backup configured" in plain.output


def test_worker_once_with_job(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("worker-proj", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )
            return p.project_id

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output


def test_worker_drains_at_once_when_sigterm_arrived_during_startup(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """A signal delivered before the event loop existed still has to stop the worker.

    Linux discards SIGTERM sent to PID 1 while its disposition is still SIG_DFL -- it is
    not queued. A worker that only ever asks the event loop therefore never learns that
    Kubernetes asked it to stop, and runs to its grace period: two hours. Observed on
    minikube, where a pod deleted 0.2s after its container started sat out the whole
    window claiming jobs nobody was waiting for.

    So the latch armed at import is consulted once the real handler is in place. Note the
    worker is started WITHOUT `--once`: the point is that a long-lived worker stops, not
    that a single-shot one finishes.
    """

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("drain-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    latch = FakeSigtermLatch(fired=True)
    wired = _ComposedWithFakeWakeup(app, sigterm=latch)
    res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert latch.releases == 1

    assert res.exit_code == 0, res.output
    assert "SIGTERM arrived during startup" in res.output
    assert "draining flag observed" in res.output
    # It must not have claimed anything on the way out.
    assert "processed one job" not in res.output


def test_worker_unknown_kind_burns_an_attempt(app: InMemoryApp, tmp_path: Path) -> None:
    """The dispatcher rejects unknown kinds as VIBEY failures -- the poison
    path is now a feature to assert, not the stub's silent ack."""

    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("poison-proj", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            job = await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )
            return job.id

    job_id = asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output

    async def inspect() -> tuple[int, str]:
        async with app.open_app() as resources:
            job = await resources.jobs.get(job_id)
            assert job is not None
            assert job.last_error is not None
            return job.attempts, str(job.last_error)

    attempts, error = asyncio.run(inspect())
    assert attempts == 1
    assert "no handler registered" in error


def test_worker_no_projects(app: InMemoryApp) -> None:

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_worker_continuous_processes_then_waits(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            p = await resources.projects.create("cont-worker", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app, _interrupted)
    res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert "processed one job" in res.output


def test_a_failing_reap_is_reported_and_the_worker_keeps_going(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """#1108 review, finding 8: one bad lease row raised out of `jobs.reap()` and killed
    the worker's drive loop. Both reaps are now guarded: reported, and the loop waits on."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("reap-fails", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _FailingHousekeeping(app, _interrupted)
    res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert "lease reap failed: a bad lease row" in res.output
    assert "queue reap failed: the broker went away" in res.output
    assert "gate reminders failed: the ledger went away" in res.output
    assert "gate timeouts failed: the gates went away" in res.output
    assert "ledger rotation failed: the window went away" in res.output
    assert wired.notifier.waited


def test_worker_invalid_engine(app: InMemoryApp) -> None:
    res = runner.invoke(Main.app, ["worker", "--engines", "nonexistent"], obj=app.composition())
    assert res.exit_code == 2


def test_worker_invalid_provider(app: InMemoryApp) -> None:
    res = runner.invoke(Main.app, ["worker", "--provider", "nonexistent"], obj=app.composition())
    assert res.exit_code == 2
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


def test_worker_project_flag_selects_that_project(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            older = await resources.projects.create(
                "older-proj", tmp_path / "older", max_cycles=1, config={}
            )
            await resources.projects.create(
                "newer-proj", tmp_path / "newer", max_cycles=1, config={}
            )
            return older.project_id

    older_id = asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--project", str(older_id)], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "project=older-proj" in res.output
    assert "no ready job" in res.output


def test_worker_unknown_project_exits_1(app: InMemoryApp, tmp_path: Path) -> None:
    from uuid import uuid4

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("some-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--project", str(uuid4())], obj=wired.composition
    )
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_worker_engines_allow_list_with_claudeloop(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("eng-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "claudeloop,codexloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_worker_engines_allow_list_without_claudeloop(app: InMemoryApp, tmp_path: Path) -> None:
    """The implementer falls back to the first allowed engine when
    claudeloop isn't in the allow list."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("eng2-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "codexloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_worker_refuses_an_allow_list_that_matches_no_engine(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--engines qwenloop` without the feature switch used to start a worker holding
    zero adapters, which then deferred every engine-driven job every five minutes,
    silently, forever. Nothing downstream can recover from that, so the allow-list has
    to be refused at startup -- with the reason and the switch that fixes it."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("no-engine-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "qwenloop"], obj=wired.composition
    )
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 2, res.output
    assert "matches none of this worker's engines" in res.output
    assert "claudeloop" in res.output
    assert "VIBEY_FEATURE_QWENLOOP=1" in res.output
    assert "declares it in [engines].enabled" in res.output
    assert "VIBEY_FEATURE_CLAUDELOOP_LOCAL" not in res.output
    assert "worker started" not in res.output


def test_worker_sweeps_qwenloop_when_the_feature_is_on(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the feature on, qwenloop is an engine this worker really runs, so it has to
    be preflighted like every other one. It was the single engine the
    startup sweep could not see: the worker selected it while its health row stayed
    empty, so the operator depending on it had no way to learn it was ineligible."""
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("standby-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "qwenloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    # Its health is read again at every selection, so "will not select" would be false.
    assert "no recorded conformance for qwenloop" not in res.output
    assert "no ready job" in res.output

    async def check() -> tuple[str, ...]:
        async with app.open_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            records = await resources.engine_health_service.list_for_project(latest.project_id)
            return tuple(sorted(r.engine_id.value for r in records))

    assert asyncio.run(check()) == ("qwenloop",)


def test_worker_sweeps_claudeloop_local_when_the_project_declares_it(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same resolver adds a declared claudeloop-local to the pool the startup sweep
    preflights (ADR-0137) -- and, with no --provider, DESIGN/DECOMPOSE stay on claudeloop."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(
                "local-proj",
                tmp_path,
                max_cycles=1,
                config={"engines": {"enabled": ["claudeloop-local"]}},
            )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "claudeloop-local"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    # Its health is read again at every selection, so "will not select" would be false.
    assert "no recorded conformance for claudeloop-local" not in res.output
    assert "provider=claudeloop" in res.output


def test_worker_defaults_to_the_sovereign_providers_from_the_project_config(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(
                "config-proj",
                tmp_path,
                max_cycles=1,
                config={"features": {"qwenloop": True}},
            )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output


def test_an_explicit_provider_still_wins_over_the_sovereign_default(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("explicit-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "scripted"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=scripted" in res.output


def test_with_no_local_engine_the_default_provider_is_gptossloop(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "0")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("paid-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    # #322 (sub-doctrine 8.b): the sovereign pair is always on, so no switch is needed.
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output


def test_worker_provider_claudeloop_constructs_live_providers(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """--provider claudeloop builds the live design provider without any
    subprocess spawn at construction time."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("live-prov-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "claudeloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output
    assert "no ready job" in res.output


def test_worker_refuses_the_deleted_opencode_provider(app: InMemoryApp) -> None:
    """The OpenCode provider was deleted with its engine (sub-doctrine 8.b): naming it is
    refused like any other unknown provider, before anything is built."""
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "opencode"], obj=app.composition()
    )
    assert res.exit_code == 2
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


def test_worker_provider_gptossloop_constructs_live_providers(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--provider gptossloop (8.a's sovereign path) builds the live design provider
    without any network call at construction time, with no evidence dir configured."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("qwenloop-prov-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(app)
    monkeypatch.delenv("VIBEY_EVIDENCE_DIR", raising=False)
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "gptossloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=gptossloop" in res.output
    assert "is now --provider" not in res.output
    assert "no ready job" in res.output


def test_worker_provider_qwenloop_picks_up_evidence_dir(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VIBEY_EVIDENCE_DIR is how the operator hands the sovereign research stage its
    reading; --provider qwenloop must actually read it rather than ignore it. `qwenloop`
    is the provider's old name, read as gptossloop and said so (ADR-0064)."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(
                "qwenloop-evidence-proj", tmp_path, max_cycles=1, config={}
            )

    asyncio.run(seed())
    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    wired = _ComposedWithFakeWakeup(app)
    monkeypatch.setenv("VIBEY_EVIDENCE_DIR", str(evidence_dir))
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "qwenloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=gptossloop" in res.output
    assert "--provider qwenloop is now --provider gptossloop (ADR-0064)" in res.output


def test_worker_parallelism_spawns_gathered_loops(app: InMemoryApp, tmp_path: Path) -> None:
    """-j 2 continuous takes the gathered branch and ends the way a pod does: SIGTERM
    while idle, both loops drain, exit 0. Not a KeyboardInterrupt from the mock --
    raised inside one of two tasks, it escapes the event loop mid-flight and left
    asyncio.run's shutdown waiting on the other loop past CI's timeout (#1255)."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("par-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(0.1)

    wired = _ComposedWithFakeWakeup(app, sigterm)
    res = runner.invoke(Main.app, ["worker", "-j", "2"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "parallelism=2" in res.output
    assert "draining on SIGTERM" in res.output


def test_worker_warns_about_engines_without_conformance(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sweep records preflight but never grants conformance -- until
    doctor --conformance --record runs, engine-driven jobs can't select."""
    # The sweep covers the two paid engines plus gptossloop, the local engine on
    # by default: pin both switches so an ambient VIBEY_FEATURE_* cannot change
    # the swept set this count asserts on.
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "1")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("sweep-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance" in res.output
    assert "doctor --conformance --record" in res.output
    assert "preflight feasibility: INFEASIBLE" in res.output
    assert "first repair: agent.availability" in res.output

    async def check() -> int:
        async with app.open_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            records = await resources.engine_health_service.list_for_project(latest.project_id)
            assert all(r.installed for r in records)
            assert all(not r.conformance_ok for r in records)
            return len(records)

    # The two paid engines, and gptossloop, the local engine on by default (ADR-0064).
    assert asyncio.run(check()) == 3


def test_worker_stays_quiet_when_every_engine_has_conformance(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    # Conformance is seeded for the swept set below (the defaults plus gptossloop),
    # so the opt-in qwenloop must stay off or its warning would rightly appear.
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "1")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "quiet-sweep-proj", tmp_path, max_cycles=1, config={}
            )
            good = PreflightResult(installed=True, version="1.0.0", auth_ok=True)
            # Every engine this worker runs: the defaults, and gptossloop (ADR-0064).
            for engine_id in (*resources.engine_adapters, EngineId.GPTOSSLOOP):
                await resources.engine_health_service.update_from_preflight(
                    project.project_id, engine_id, good, conformance_ok=True
                )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance" not in res.output
    assert "preflight feasibility: UNKNOWN" in res.output
    assert "no measured shortfall" in res.output


def test_worker_azure_az_requires_a_logged_in_cli(app: InMemoryApp, tmp_path: Path) -> None:
    _seed_cloud_project(app, tmp_path, {"deploy": {"target": "azure"}})
    wired = _CloudWorker(
        app, {"az": CommandResult(1, "", "Please run 'az login' to setup account.")}
    )

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 1, res.output
    assert "az login" in res.output
    assert wired.cli.calls == [AzCliClientAdapter.PREFLIGHT_ARGV]


def test_worker_azure_az_builds_the_real_adapter_when_logged_in(
    app: InMemoryApp, tmp_path: Path
) -> None:
    _seed_cloud_project(app, tmp_path, {"deploy": {"target": "azure"}})
    wired = _CloudWorker(app, {"az": CommandResult(0, "", "")})

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "deploy_target=azure cloud=cli" in res.output
    assert wired.cli.calls == [AzCliClientAdapter.PREFLIGHT_ARGV]


def test_worker_wait_for_project_polls_until_one_appears(app: InMemoryApp, tmp_path: Path) -> None:
    """A long-lived deployment must not exit when no project exists yet:
    exiting is a restart loop that ends only when a human creates one, and
    the crash counter makes a healthy worker look broken (observed on a
    real minikube install before this flag). The project is created from
    inside the sleep, exactly as it would be while a Deployment waits."""

    async def create_project() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("late", tmp_path, max_cycles=1, config={})

    sleep = InstantSleep(create_project)
    wired = _ComposedWithFakeWakeup(app, sleep=sleep)
    res = runner.invoke(
        Main.app,
        ["worker", "--wait-for-project", "1", "--once"],
        obj=wired.composition,
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert "no project yet; polling every 1s" in res.output
    assert sleep.durations == [1.0]


def test_worker_drains_on_sigterm_rather_than_claiming_more(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """Kubernetes scale-in is SIGTERM, a wait, then SIGKILL. Before this,
    the worker ignored SIGTERM entirely: measured on minikube, a pod kept
    processing jobs 77s after the signal and five 'terminated' pods still
    held live Postgres connections while the Deployment reported 0/0.
    Scale-to-zero freed nothing and the eventual SIGKILL would land
    mid-session. The signal arrives here exactly where a real scale-in
    delivers it -- while the worker sits idle waiting for the next job."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("drain", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        # Let the loop's signal self-pipe deliver it before the next claim.
        await asyncio.sleep(0.1)

    wired = _ComposedWithFakeWakeup(app, sigterm)
    res = runner.invoke(Main.app, ["worker", "-j", "1"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert "draining on SIGTERM" in res.output
    # The point of the flag: it stopped claiming. One idle wait, then out.
    assert wired.notifier.waited == 1


def test_recover_all_projects(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            _ = resources

    asyncio.run(seed())

    result = runner.invoke(Main.app, ["recover", "--all"], obj=app.composition())
    assert result.exit_code == 0
    assert "Recovered 0 stuck job(s)." in result.stdout


def test_recover_counts_the_jobs_it_put_back(app: InMemoryApp, tmp_path: Path) -> None:
    """The bug this guards: the count came from a pattern written
    r"UPDATE (\\d+)" -- a doubled backslash, so it looked for a literal
    backslash and never matched asyncpg's "UPDATE 1" status tag. Every
    recovery, however many rows it reset, reported `Recovered 0 stuck job(s).`
    """

    async def seed() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "recover-count", tmp_path, max_cycles=1, config={}
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(
                        project.project_id, project.cycle, "test.work", "1"
                    ),
                    requirement={},
                )
            )
            # A worker that crashed mid-job leaves exactly this behind: a job
            # in `leased`, with a lease nobody will ever heartbeat again.
            leased = await resources.jobs.claim(
                project.project_id, owner="crashed-worker", lease=timedelta(minutes=5)
            )
            assert leased is not None
            return project.project_id

    project_id = asyncio.run(seed())

    result = runner.invoke(
        Main.app, ["recover", "--project", str(project_id)], obj=app.composition()
    )
    assert result.exit_code == 0
    assert "Recovered 1 stuck job(s)." in result.stdout


def _project_with_a_leased_job(app: InMemoryApp, tmp_path: Path, name: str) -> UUID:
    """What a crashed worker leaves behind: a job in `leased` that nothing will heartbeat."""

    async def seed() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create(name, tmp_path, max_cycles=1, config={})
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(
                        project.project_id, project.cycle, "test.work", "1"
                    ),
                    requirement={},
                )
            )
            leased = await resources.jobs.claim(
                project.project_id, owner="crashed-worker", lease=timedelta(minutes=5)
            )
            assert leased is not None
            return project.project_id

    return asyncio.run(seed())


def test_recover_dry_run_counts_the_leased_jobs_and_changes_nothing(
    app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = _project_with_a_leased_job(app, tmp_path, "recover-dry")

    dry = runner.invoke(
        Main.app, ["recover", "--project", str(project_id), "--dry-run"], obj=app.composition()
    )
    assert dry.exit_code == 0, dry.output
    assert "would recover 1 stuck job(s)" in dry.output

    everyone = runner.invoke(Main.app, ["recover", "--all", "--dry-run"], obj=app.composition())
    assert everyone.exit_code == 0 and "would recover" in everyone.output

    real = runner.invoke(Main.app, ["recover", "--project", str(project_id)], obj=app.composition())
    assert "Recovered 1 stuck job(s)." in real.output  # the dry runs left it leased


def test_recover_stop_workers_stops_them_first_and_then_resets_the_leases(
    app: InMemoryApp,
    tmp_path: Path,
) -> None:
    project_id = _project_with_a_leased_job(app, tmp_path, "recover-stop")
    stopper = FakeWorkerStopper()

    result = runner.invoke(
        Main.app,
        ["recover", "--project", str(project_id), "--stop-workers", "--grace", "3"],
        obj=app.composition(worker_stopper=lambda: stopper),
    )

    assert result.exit_code == 0, result.output
    assert stopper.stopped
    assert "stopping these processes:" in result.output and "worker 4242" in result.output
    assert "Recovered 1 stuck job(s)." in result.output


def test_recover_stop_workers_refuses_to_reset_while_a_worker_survives(
    app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = _project_with_a_leased_job(app, tmp_path, "recover-survivor")
    stopper = FakeWorkerStopper(survivors=(4242,))

    refused = runner.invoke(
        Main.app,
        ["recover", "--project", str(project_id), "--stop-workers"],
        obj=app.composition(worker_stopper=lambda: stopper),
    )

    assert refused.exit_code == 1
    assert "still running after SIGKILL: 4242" in refused.output
    assert "Recovered" not in refused.output
    again = runner.invoke(
        Main.app, ["recover", "--project", str(project_id)], obj=app.composition()
    )
    assert "Recovered 1 stuck job(s)." in again.output  # nothing was reset


def test_recover_stop_workers_dry_run_lists_the_workers_and_signals_none(
    app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = _project_with_a_leased_job(app, tmp_path, "recover-stop-dry")
    stopper = FakeWorkerStopper()

    result = runner.invoke(
        Main.app,
        ["recover", "--project", str(project_id), "--stop-workers", "--dry-run"],
        obj=app.composition(worker_stopper=lambda: stopper),
    )

    assert result.exit_code == 0, result.output
    assert "would stop these processes:" in result.output and not stopper.stopped
    assert "would recover 1 stuck job(s)" in result.output


def test_recover_with_project(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            _ = resources

    asyncio.run(seed())

    import uuid

    pid = str(uuid.uuid4())
    result = runner.invoke(Main.app, ["recover", "--project", pid], obj=app.composition())
    assert result.exit_code == 0
    assert "Recovered 0 stuck job(s)." in result.stdout


@pytest.mark.parametrize(("engine", "credential"), _DECLARED_CREDENTIALS)
def test_the_startup_preflight_probes_with_the_projects_declared_environment(
    app: InMemoryApp,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    engine: EngineId,
    credential: str,
) -> None:
    monkeypatch.setenv(credential, "declared-secret")

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(
                "declared-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"engines": {engine.value: [credential]}}},
            )

    asyncio.run(seed())
    preflights = ScriptedPreflights()
    wired = _ComposedWithFakeWakeup(app, engine_adapter=preflights.wrap)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert preflights.probed[engine.value].get(credential) == "declared-secret"
    assert "VIBEY_PG_URL" not in preflights.probed[engine.value]
    # Declared for one engine, it reaches that engine only.
    others = [e for e in preflights.probed if e != engine.value]
    assert others and all(credential not in preflights.probed[e] for e in others)


def _run_worker_with_auto_accept(
    app: InMemoryApp, tmp_path: Path, sweep: ScriptedSweep, *args: str
) -> Result:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("auto-accept", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(app, _interrupted, design_auto_accept=sweep)
    result = runner.invoke(
        Main.app, ["worker", "--auto-accept-design", *args], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    return result


def test_worker_auto_accept_design_says_what_it_will_do_and_what_it_did(
    app: InMemoryApp, tmp_path: Path
) -> None:

    sweep = ScriptedSweep(
        DesignAutoAcceptReport(
            project_id=None, accepted=True, message="accepted the design; entered build"
        )
    )

    res = _run_worker_with_auto_accept(app, tmp_path, sweep)

    assert "auto-accept-design: on, accepting the synthesized spec" in res.output
    assert "auto-accept-design: accepted the design; entered build" in res.output
    assert sweep.scopes


def test_worker_auto_accept_design_imports_the_named_spec_and_survives_a_failed_sweep(
    app: InMemoryApp,
    tmp_path: Path,
) -> None:
    spec_file = tmp_path / "reviewed.json"
    spec_file.write_text(
        json.dumps(
            {
                "objective": "Ship",
                "walking_skeleton": "one path",
                "criteria": [
                    {
                        "criterion_id": "C1",
                        "given": "g",
                        "when": "w",
                        "then": "t",
                        "fit": "f",
                    }
                ],
            }
        )
    )
    sweep = ScriptedSweep(RuntimeError("the database went away"))

    res = _run_worker_with_auto_accept(app, tmp_path, sweep, "--accept-spec-json", str(spec_file))

    assert f"importing {spec_file} first" in res.output
    assert "design auto-accept failed: the database went away" in res.output


def test_worker_says_which_acceptances_it_will_give(app: InMemoryApp, tmp_path: Path) -> None:

    sweep = ScriptedSweep(GateAutoAnswerReport(project_id=None))

    res = _run_worker_with_acceptances(app, tmp_path, sweep, "--auto-accept-all")

    assert (
        "REVIEW approvals (accept), the deployment choice (local_only, never deploy)" in res.output
    )
    assert "auto-accept-design: on, accepting the synthesized spec" in res.output
    assert "spending gates and every deployment gate still wait for you" in res.output
    assert sweep.scopes


def _run_worker_with_acceptances(
    app: InMemoryApp, tmp_path: Path, sweep: ScriptedSweep, *args: str
) -> Result:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("acceptances", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(
        app,
        _interrupted,
        gate_auto_answer_sweep=sweep,
        design_auto_accept=ScriptedSweep(
            DesignAutoAcceptReport(project_id=None, accepted=False, message="waiting")
        ),
    )
    result = runner.invoke(Main.app, ["worker", *args], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    return result


def _seed_cloud_project(
    app: InMemoryApp, tmp_path: Path, config: dict[str, object], *, name: str = "cloud-proj"
) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(name, tmp_path, max_cycles=1, config=config)

    asyncio.run(seed())


def test_worker_azure_az_refuses_a_project_targeting_openstack(
    app: InMemoryApp, tmp_path: Path
) -> None:
    _seed_cloud_project(app, tmp_path, {})
    wired = _CloudWorker(app)

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 2, res.output
    assert 'target = "azure"' in res.output and "'openstack'" in res.output
    assert wired.cli.calls == []


def test_worker_cloud_cli_preflights_openstack_for_the_default_target(
    app: InMemoryApp, tmp_path: Path
) -> None:
    _seed_cloud_project(app, tmp_path, {})
    wired = _CloudWorker(app, {"openstack": CommandResult(0, "proj-1\n", "")})

    res = runner.invoke(Main.app, ["worker", "--cloud", "cli", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "deploy_target=openstack cloud=cli" in res.output
    assert wired.cli.calls == [OpenStackCliAdapter.PREFLIGHT_ARGV]


@pytest.mark.parametrize(
    "answer",
    [
        CommandResult(1, "", "Missing value auth-url"),
        FileNotFoundError(2, "No such file or directory", "openstack"),
    ],
    ids=["no-credentials", "no-cli"],
)
def test_worker_cloud_cli_refuses_an_openstack_it_cannot_reach(
    app: InMemoryApp, tmp_path: Path, answer: CommandResult | BaseException
) -> None:
    _seed_cloud_project(app, tmp_path, {})
    wired = _CloudWorker(app, {"openstack": answer})

    res = runner.invoke(Main.app, ["worker", "--cloud", "cli", "--once"], obj=wired.composition)

    assert res.exit_code == 1, res.output
    assert "--cloud cli with [deploy].target = 'openstack' requires OpenStack" in res.output


@pytest.mark.parametrize(
    ("stored", "target"),
    [({}, "azure"), ({"deploy": {"target": "openstack"}}, "openstack")],
    ids=["repository-answers", "stored-wins"],
)
def test_worker_takes_the_stored_deploy_table_over_the_repositorys(
    app: InMemoryApp, tmp_path: Path, stored: dict[str, object], target: str
) -> None:
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "azure"\n', encoding="utf-8")
    _seed_cloud_project(app, tmp_path, stored)
    wired = _CloudWorker(app)

    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert f"deploy_target={target} cloud=memory" in res.output
    assert wired.cli.calls == []


def test_worker_refuses_an_invalid_deploy_declaration(app: InMemoryApp, tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "aws"\n', encoding="utf-8")
    _seed_cloud_project(app, tmp_path, {})

    res = runner.invoke(Main.app, ["worker", "--once"], obj=_CloudWorker(app).composition)

    assert res.exit_code == 3, res.output
    assert "deploy.target" in res.output


@pytest.mark.parametrize("flag", [["--cloud", "cli"], ["--azure", "az"]], ids=["cloud", "azure"])
def test_all_projects_picks_each_projects_cloud_and_refuses_only_the_one_it_cannot(
    app: InMemoryApp, tmp_path: Path, flag: list[str]
) -> None:
    refused_target = "azure" if flag[0] == "--cloud" else "openstack"

    async def seed() -> None:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "stuck", tmp_path, max_cycles=1, config={"deploy": {"target": refused_target}}
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(project.project_id, 1, "t", "stuck"),
                    requirement={},
                )
            )

    asyncio.run(seed())
    wired = _CloudWorker(app, {"az": CommandResult(1, "", "Please run 'az login'")})

    res = runner.invoke(
        Main.app, ["worker", "--all-projects", "--once", *flag], obj=wired.composition
    )

    assert res.exit_code == 0, res.output
    assert "project stuck refused: its jobs stay queued" in res.output
    assert "no ready job" in res.output


def test_a_worker_with_no_measurement_port_starts_no_ticker(
    app: InMemoryApp, tmp_path: Path
) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("unmeasured", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithoutMeasurements(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


class _ComposedWithRecordingConsumer(_ComposedWithFakeWakeup):
    """Records what the worker tells its queue consumer."""

    def __init__(self, app: InMemoryApp) -> None:
        super().__init__(app)
        self.consumer = RecordingQueueConsumerControl()

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with super().open_app() as resources:
            yield dataclasses.replace(resources, queue_consumer=self.consumer)


def test_worker_sets_prefetch_to_its_parallelism_and_drains_on_exit(
    app: InMemoryApp, tmp_path: Path
) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("prefetch-worker", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithRecordingConsumer(app)
    res = runner.invoke(Main.app, ["worker", "-j", "3", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    (count,) = wired.consumer.prefetch
    assert f"parallelism={count}" in res.output
    assert wired.consumer.drains == 1


@pytest.mark.parametrize("argv", [["worker", "--once"], ["worker", "--all-projects", "--once"]])
def test_worker_eternity_runs_one_lane(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("eternity", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())
    lane = tmp_path / "lane"
    (tmp_path / "vibey.toml").write_text(f'[eternity]\nlock_file = "{lane}"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, [*argv, "--eternity", "-j", "4"], obj=wired.composition)
    assert res.exit_code == 0, res.output
    assert "eternity: one lane at a time" in res.output


def test_worker_refuses_a_bad_eternity_table(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def seed_empty() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("bad-eternity", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())
    (tmp_path / "vibey.toml").write_text("[eternity]\nspeed = 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    wired = _ComposedWithFakeWakeup(app)
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert res.exit_code == 2, res.output
    assert "no key 'speed'" in res.output


def test_worker_skips_a_finished_project_and_names_the_one_it_serves(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """The newest project used to be served even when it had ended."""

    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create("live-one", tmp_path / "a", max_cycles=1, config={})
            ended = await resources.projects.create(
                "ended-one", tmp_path / "b", max_cycles=1, config={}
            )
            await resources.projects.transition(
                ended.project_id, expected=ended.phase, to=Phase.DONE
            )

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(app)

    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "serving project live-one" in res.output


def test_a_stored_skip_does_not_hide_the_target_the_file_declares(
    app: InMemoryApp, tmp_path: Path
) -> None:
    """A project created before 3.0.0 stored no [deploy] table; refreshing `skip` into it
    must not switch its cloud to the default."""
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "azure"\n')
    _seed_cloud_project(app, tmp_path, {"deploy": {"skip": True}})
    wired = _CloudWorker(app, {"az": CommandResult(0, "", "")})

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "deploy_target=azure" in res.output
