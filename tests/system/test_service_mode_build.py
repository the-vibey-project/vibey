# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One BUILD, end to end, in service mode (vibey#1029).

The worker is `build_full_worker` with `engines.invocation = service`; the loop is the real
`LoopServiceComposition` in this process; the engine is a real subprocess standing in for the
`claudeloop` binary, started by the loop's seat host. Nothing between the job queue and the
merged commit is faked but that binary: probes, the run request, the broker, the run directory
on the shared disk, the result and the integration are the production path. DESIGN uses the
scripted providers, which run no engine.

It runs over the in-memory broker everywhere, and over RabbitMQ where VIBEY_TEST_AMQP_URL is
set, as CI sets it.
"""

import asyncio
import os
import subprocess  # nosec B404 - fixed argv, never shell=True
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from tests.fakes.loops import FakeModelRuntime
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.services.build_dependency_wait import BuildDependencyWait
from vibey.application.engine.services.design_acceptance_service import DesignAcceptanceService
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.loop_service_composition import LoopServiceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.loop_client import LoopClient
from vibey.infrastructure.engine.services.loop_run_web import LoopRunWeb
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)

pytestmark = pytest.mark.system

#: Stands in for `claudeloop`: it answers the two probes, and for a run does what a finished
#: session does -- commits work in the worktree and leaves a run directory saying so. `calls`
#: records each invocation, so the test can tell that the loop service ran it.
ENGINE = """#!{python}
import json, os, pathlib, subprocess, sys

args = sys.argv[1:]
with open({calls!r}, "a") as calls:
    calls.write(args[0] + "\\n")
if args[0] == "--version":
    print("claudeloop 9.9.9")
elif args[0] == "run":
    run_id = args[args.index("--run-id") + 1]
    cwd = pathlib.Path(args[args.index("--cwd") + 1])
    run_dir = cwd / ".claudeloop" / "runs" / run_id
    run_dir.mkdir(parents=True)
    work = cwd / "src" / ("built_" + run_id.replace("-", "") + ".py")
    work.write_text("BUILT = True\\n")
    git = ["git", "-C", str(cwd)]
    subprocess.run([*git, "add", "src"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "feat: built in service mode"], check=True)
    events = [
        {{"event_type": "turn.completed", "payload": {{"cost_usd": 0.01}}}},
        {{"event_type": "finished", "payload": {{"success": True, "summary": "done"}}}},
    ]
    (run_dir / "events.jsonl").write_text("".join(json.dumps(e) + "\\n" for e in events))
    (run_dir / "meta.json").write_text(json.dumps({{"run_id": run_id, "status": "finished"}}))
"""


class OneBinary:
    """The executable locator of a machine where `claudeloop` is the script above."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def which(self, name: str) -> str | None:
        return str(self._path) if name == "claudeloop" else None


class SkippingClock(SystemClock):
    """The machine's clock, plus the waits the test has skipped. It keeps running, so rows
    stamped one after another still sort in that order."""

    def __init__(self) -> None:
        self._skipped = timedelta()

    def now(self) -> datetime:
        return super().now() + self._skipped

    def skip(self, wait: timedelta) -> None:
        self._skipped += wait


def _git(repo: Path, *argv: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT"))}
    done = subprocess.run(  # nosec B603 B607
        ("git", "-C", str(repo), *argv), check=True, capture_output=True, text=True, env=env
    )
    return done.stdout


def _repo(root: Path) -> Path:
    repo = root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "app.py").write_text("def main() -> int:\n    return 0\n")
    _git(root, "init", "-q", str(repo))
    _git(repo, "config", "user.email", "e2e@vibey.local")
    _git(repo, "config", "user.name", "vibey e2e")
    _git(repo, "config", "core.hooksPath", "/dev/null")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


@pytest.fixture(params=["in-memory", "rabbitmq"])
def broker(request: pytest.FixtureRequest) -> tuple[str, Callable[[AmqpSettings], object]]:
    """The URL both ends are configured with, and how each gets its client."""
    if request.param == "in-memory":
        shared = InMemoryAmqpClient()
        return "amqp://e2e:e2e@in-memory/", lambda settings: shared
    url = os.environ.get("VIBEY_TEST_AMQP_URL")
    if not url:
        pytest.skip("VIBEY_TEST_AMQP_URL is not set")
    return url, AmqpClient


async def test_a_build_runs_on_a_loop_service_and_its_work_is_integrated(
    tmp_path: Path,
    broker: tuple[str, Callable[[AmqpSettings], object]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url, client_of = broker
    root = tmp_path.resolve()
    # The worker keeps its probe directory in the user's state folder; here that is under the
    # loop's root, where a probe has to be, and never the real one.
    monkeypatch.setenv("HOME", str(root / "home"))
    monkeypatch.setenv("XDG_STATE_HOME", str(root / "home" / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "home" / "config"))
    repo = _repo(root)
    calls = root / "calls"
    binary = root / "claudeloop"
    binary.write_text(ENGINE.format(python=sys.executable, calls=str(calls)))
    binary.chmod(0o755)
    prefix = f"vibeye2e{uuid4().hex[:8]}"
    config = Config.parse_config(
        {
            "project": {"name": "service-e2e"},
            "engines": {"invocation": "service"},
            "bus": {"prefix": prefix},
            "loop_services": {"root": str(root), "state_dir": str(root / "loop-state")},
        }
    )
    environ = {
        **{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT"))},
        "VIBEY_ENGINE_INVOCATION": "service",
        "VIBEY_BUS_AMQP_URL": url,
    }
    settings = EngineInvocationSettings.from_sources(config, environ)
    clock = SystemClock()

    loop_service = LoopServiceComposition(
        config=config,
        environ=environ,
        clock=clock,
        instance="e2e-loop",
        amqp_factory=client_of,  # type: ignore[arg-type]
        runtime_factory=lambda **_: FakeModelRuntime(),
        locator=OneBinary(binary),
        web=LoopRunWeb(hub=None, snapshots=None),
    )
    process = await loop_service.build(
        loop_id=Loop.PAIDLOOP, role=LoopServiceRole.ALL, seats=(), capacity=None
    )
    await process.start()
    amqp = client_of(AmqpSettings(url, connection_name="vibey.e2e.worker"))
    await amqp.connect()  # type: ignore[attr-defined]
    client = LoopClient(
        amqp=amqp,  # type: ignore[arg-type]
        names=RunQueueNames(prefix=settings.prefix),
        codec=RunProtocolCodec(),
        clock=clock,
    )
    await client.start()
    # The queue's own clock, so an item waiting for what it builds on is not waited for in
    # real time: the loop service and its client keep the machine's.
    queue_clock = SkippingClock()
    app = InMemoryApp(InMemoryResourcesFactory(queue_clock))
    try:
        async with (
            asyncio.timeout(90),
            app.open_app() as memory,
        ):
            resources = replace(memory, engine_invocation=settings, loop_client=client)
            project = await resources.projects.create("service-e2e", repo, max_cycles=2, config={})
            project_id = project.project_id
            await resources.projects.transition(project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project_id,
                    cycle=project.cycle,
                    phase=Phase.DESIGN,
                    kind="design.interview",
                    idempotency_key=Job.idempotency_key(
                        project_id, project.cycle, "design.interview", "interactive"
                    ),
                    requirement={"effort": "high"},
                )
            )

            # Health is recorded from a probe over the bus, as the worker's preflight does.
            descriptor = ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP]
            local = {EngineId.CLAUDELOOP: _Unused(descriptor)}
            adapters = BootstrapSupport.worker_engine_adapters(
                resources,
                local,  # type: ignore[arg-type]
                owner="e2e-worker",
            )
            preflight = await adapters[EngineId.CLAUDELOOP].preflight()
            assert preflight.installed and preflight.version == "9.9.9", preflight.detail
            await resources.engine_health_service.update_from_preflight(
                project_id, EngineId.CLAUDELOOP, preflight, conformance_ok=True
            )
            worker = BootstrapSupport.build_full_worker(
                resources=resources,
                project=project,
                design_provider=ScriptedDesignProvider(),
                visual_provider=ScriptedVisualProvider(),
                decomposer=ScriptedWorkPlanProducer(),
                owner="e2e-worker",
                engine_adapters=local,  # type: ignore[arg-type]
                allow_list=frozenset({EngineId.CLAUDELOOP}),
            )

            accepted = False
            while True:
                current = await resources.projects.get(project_id)
                assert current is not None
                if current.phase is Phase.REVIEW:
                    break
                if await worker.run_once(project_id):
                    continue
                gates = await resources.gates.open_for_project(project_id)
                if gates:
                    await resources.gates.answer(
                        gates[0].gate_id,
                        answer={"answers": {f"q-{n}": "yes" for n in range(1, 13)}},
                        answered_by="e2e",
                    )
                elif current.phase is Phase.DESIGN and not accepted:
                    await DesignAcceptanceService(
                        projects=resources.projects,
                        ledger=resources.design_ledger,
                        specs=resources.design_specs,
                        jobs=resources.jobs,
                        clock=resources.clock,
                    ).accept(project_id, visual_choice=VisualDecision.DECLINED)
                    accepted = True
                else:
                    # A job deferred until its dependency is integrated: that time has passed.
                    queue_clock.skip(BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT)
                    await asyncio.sleep(0)

            health = await resources.engine_health_service.list_for_project(project_id)
            jobs = [
                job
                for job in app.factory.persistence.jobs.store.jobs.values()
                if job.project_id == project_id
            ]
    finally:
        await client.stop()
        await process.stop(5.0)
        await loop_service.aclose()
        await amqp.close()  # type: ignore[attr-defined]

    ran = calls.read_text().split()
    # Walking skeleton and one item, each implemented and verified by the loop's subprocess.
    assert ran.count("run") == 4
    assert "--version" in ran and "doctor" in ran
    assert sum(record.cost_usd_cycle for record in health) > 0
    outcomes = Counter((job.kind, str(job.state)) for job in jobs)
    for kind in ("build.implement", "build.verify", "build.integrate"):
        assert outcomes[(kind, "succeeded")] == 2, outcomes
    # What the loop's subprocess committed, in every run, is on the branch BUILD integrates into.
    integration = WorktreeNaming(project_id, cycle=project.cycle).integration_branch
    assert _git(repo, "log", "--pretty=%s", integration).count("feat: built in service mode") == 4


class _Unused:
    """The engine as the worker knows it before service mode swaps in the bus adapter: only its
    place in the pool is read. Running it would be a failure of the thing under test."""

    def __init__(self, descriptor: object) -> None:
        self.descriptor = descriptor
