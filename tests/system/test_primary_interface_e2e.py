# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A whole project, driven in plain words through the primary interface (ADR-0108, issue #1953).

One story, told twice: once to the real `vibey acp` agent (what an editor such as Zed
speaks to) and once to the real `vibey mcp` server (the tool calls a host LLM makes). A person
says "use vibey to build me a mobile app for ordering pizza online", and a project goes
INTAKE -> DESIGN -> BUILD -> REVIEW -> DONE, with the person answering what may be answered in
the chat and the host answering what spends money.

What is real:

- The hub is `ServeCommand.run`, the code under `vibey serve`, in this process: its HTTP app,
  scopes, authenticators, ACP session store and run-input routes, over the test PostgreSQL as
  the restricted application role. The agent and the server are the real command lines in
  sealed child processes (`IsolatedAcpAgent`), finding the hub through its `serving.json` and
  the agent token, as they do on a person's computer.
- A project is made by `vibey new` and the hub's own folder step (`CliProjectLifecycle`): a git
  repository, an intake in the DESIGN ledger and the first DESIGN job queued.
- The worker is `build_full_worker`, run a step at a time, with `ScriptedEngine` adapters and the
  scripted DESIGN, visual and decompose providers standing in for models. Every queue
  transition, gate parked and resumed, worktree, merge, review command and ledger write is the
  production path.
- The `budget_exhausted` gate is the budget brake's own: a cap below what the cycle has
  spent, set through `project_budgets`, parks the next BUILD session before any engine runs.
- The host's answers are `vibey answer ...` run as a command, as the person would run it.

What is faked, and why:

- No worker daemon. `CliProjectLifecycle` runs `vibey retry --start-worker` after `vibey new`
  to start a detached worker; that one command is recorded and not run (`HostCommands`), and
  this test steps the same worker itself, so it can stop where a person is needed.
- `vibey new` is run with `--ignore-sabbath`: from Friday sundown to Saturday sundown it exits
  75 by design (sub-doctrine 8.i), and a test must not depend on the weekday.
- DESIGN's acceptance (`DesignAcceptanceService.accept`) is the host's step, as in
  `test_full_worker_faked.py`: nothing in the chat offers it.

Module-level test functions and helpers rather than classes with interfaces beside them
(ADR-0016): the rule is for production code and pytest collects functions.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import subprocess  # nosec B404 - fixed argv, never shell=True
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final
from uuid import UUID

import asyncpg
import pytest
from acp import PROTOCOL_VERSION
from acp.client.connection import ClientSideConnection
from acp.schema import ClientCapabilities, Implementation, TextContentBlock

import vibey.infrastructure.engine.controllers.cli_project_lifecycle as cli_project_lifecycle
from tests.db_roles import TestDatabaseRoles
from tests.fakes.build import BuildingEngine
from tests.system.acp_conformance_client import AcpConformanceClient
from tests.system.acp_isolated_agent import IsolatedAcpAgent
from vibey.application.engine.services.design_acceptance_service import DesignAcceptanceService
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.serve_command import ServeCommand
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.uvicorn_server import UvicornServer
from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
    HubAuthenticatorInterface,
)
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)

pytestmark = [pytest.mark.system, pytest.mark.real_acp_user_config, pytest.mark.integration]
ROLES = TestDatabaseRoles.from_environ(os.environ)

SENTENCE: Final = "use vibey to build me a mobile app for ordering pizza online"
"""What the person says, with no project active."""
WANTED: Final = "build me a mobile app for ordering pizza online"
"""What vibey takes the intake to be: the sentence without the words that address vibey."""
WAIT: Final = 60.0
"""The bound on every wait: met in seconds on a healthy machine."""
LONG_RUN: Final = 400
RETRY_BACKOFF: Final = 0.2  # seconds the host waits between worker steps while a retry is parked
"""Steps of the worker one stretch of the story may take before it is called stuck."""
REVIEW_CONFIG: Final[dict[str, object]] = {
    "review": {"security_commands": [["bandit", "-q", "-r", "src"]]},
    "gates": {"isolate_python_env": False},
}
"""REVIEW ships no default security command, and a scratch project has no tooling of its own;
`test_full_worker_faked.py` configures the same two things for the same reasons."""
CHILD: Final = (
    "import sys; from vibey.cli.engine.controllers.main import Main; Main.run(sys.argv[1:])"
)
"""What the `vibey` console script runs, with the arguments after it."""
UNSPENDABLE: Final = frozenset({HubScope.SPEND, HubScope.BUMP, HubScope.WORKFLOWS})
"""What the agent principal must never hold (ADR-0100)."""


@pytest.fixture(autouse=True)
def _an_empty_schema_the_application_role_runs_on(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = os.environ["VIBEY_TEST_DATABASE_URL"]

    async def fresh() -> None:
        conn = await asyncpg.connect(owner)
        try:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        finally:
            await conn.close()
        await ROLES.restore(owner, BootstrapSupport.migrations_dir())

    asyncio.run(fresh())
    monkeypatch.setenv("VIBEY_PG_URL", ROLES.app_dsn(owner))


# -- the host: the hub, its worker's steps, and the commands a person runs there ------------


class HostCommands:
    """`VibeyCommandRunnerInterface` for the hub's project steps: the real `vibey` command line,
    run in a child process, except the one command that would start a worker daemon."""

    ran: list[tuple[str, ...]] = []
    """Every command the hub asked for, in order (a class attribute: the hub builds its own)."""
    skipped: list[tuple[str, ...]] = []
    """The `--start-worker` commands it was not allowed to run."""

    def run(self, args: Sequence[str]) -> HubCommandResult:
        argv = tuple(args)
        self.ran.append(argv)
        if "--start-worker" in argv:
            self.skipped.append(argv)
            return HubCommandResult(0, "the test steps the worker itself", "")
        extra = ["--ignore-sabbath"] if argv[0] == "new" else []
        return run_vibey([*argv, *extra])


def run_vibey(argv: Sequence[str]) -> HubCommandResult:
    """`vibey <argv>` in a child process on the test database. Module-level: the one place this
    test runs the command line."""
    done = subprocess.run(  # nosec B603 - this interpreter, a fixed argument list
        [sys.executable, "-c", CHILD, *argv],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    return HubCommandResult(done.returncode, done.stdout, done.stderr)


class PrincipalTape:
    """The authenticator the hub's app asks, wrapped: remembers who every request proved to be,
    so the test can say what the agent principal held."""

    def __init__(self, inner: HubAuthenticatorInterface, seen: list[tuple[str, frozenset[Any]]]):
        self._inner = inner
        self._seen = seen

    async def authenticate(self, request: HubRequest) -> Any:
        found = await self._inner.authenticate(request)
        if found is not None:
            self._seen.append((found.name, frozenset(found.scopes)))
        return found


class TapingFactory:
    """The hub's app factory with every authenticator wrapped in a `PrincipalTape`."""

    def __init__(self, inner: Any, seen: list[tuple[str, frozenset[Any]]]) -> None:
        self._inner = inner
        self._seen = seen

    def build(self, service: Any, *, authenticator: Any, **rest: Any) -> Any:
        return self._inner.build(
            service, authenticator=PrincipalTape(authenticator, self._seen), **rest
        )


class StoppableServer(UvicornServer):
    """The hub's own server, that this test can ask to stop: uvicorn's `should_exit`, so the
    hub ends as it does on a signal and not by a cancelled task."""

    def __init__(self) -> None:
        self.running: Any = None

    async def serve(self, app: Any, *, sockets: Sequence[Any], tls: Any = None) -> None:
        import uvicorn

        config = uvicorn.Config(
            app, log_level="warning", proxy_headers=False, server_header=False, date_header=False
        )
        self.running = uvicorn.Server(config)
        await self.running.serve(sockets=list(sockets))

    def stop(self) -> None:
        if self.running is not None:
            self.running.should_exit = True


@dataclass
class Host:
    """The computer the person's agent talks to."""

    resources: AppResources
    agent: IsolatedAcpAgent
    projects_root: Path
    seen: list[tuple[str, frozenset[Any]]]
    adapters: dict[EngineId, ScriptedEngine]
    tmp: Path
    accepted: set[UUID] = field(default_factory=set)
    worker: Any = None
    # How the host waits for a retry's backoff to pass: injected so a test may move it, and
    # named so no literal real-clock sleep sits in the test (tests/meta/real_sleeps.toml).
    pause: Callable[[float], Awaitable[None]] = asyncio.sleep

    async def project(self) -> Any:
        """The one project the story makes."""
        found = await self.resources.projects.list_all()
        assert len(found) == 1, [p.name for p in found]
        return found[0]

    async def open_gates(self) -> list[Any]:
        return list(await self.resources.gates.open_all())

    async def prepare_worker(self, project_id: UUID) -> None:
        """Build the worker for the project the chat made, as `vibey worker` builds it: scripted
        engines for the models, and a scratch source tree its review commands can pass."""
        project = await self.resources.projects.get(project_id)
        assert project is not None
        repo = project.repo_path
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "app.py").write_text("def main() -> int:\n    return 0\n")
        git_env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT"))}
        for args in (
            ["config", "user.email", "e2e@vibey.local"],
            ["config", "user.name", "vibey e2e"],
            ["config", "core.hooksPath", "/dev/null"],
            ["add", "."],
            ["commit", "-q", "-m", "chore: a source tree the review commands can read"],
        ):
            subprocess.run(  # nosec B603 B607 - fixed argv
                ["git", "-C", str(repo), *args], check=True, capture_output=True, env=git_env
            )
        for engine_id, adapter in self.adapters.items():
            await self.resources.engine_health_service.update_from_preflight(
                project_id, engine_id, await adapter.preflight(), conformance_ok=True
            )
        self.worker = BootstrapSupport.build_full_worker(
            resources=self.resources,
            project=dataclasses.replace(project, config={**project.config, **REVIEW_CONFIG}),
            design_provider=ScriptedDesignProvider(),
            visual_provider=ScriptedVisualProvider(),
            decomposer=ScriptedWorkPlanProducer(),
            owner="e2e-worker",
            engine_adapters=self.adapters,
        )

    async def work_until_a_person_is_needed(self, project_id: UUID) -> str:
        """Step the worker until a gate is open (returns its kind), the project is DONE
        (returns "done"), or only the host's DESIGN acceptance is left (the host does it:
        returns "accepted")."""
        for _ in range(LONG_RUN):
            if await self.worker.run_once(project_id):
                continue
            gates = await self.resources.gates.open_for_project(project_id)
            if gates:
                return gates[0].kind
            current = await self.resources.projects.get(project_id)
            assert current is not None
            if current.phase is Phase.DONE:
                return "done"
            if current.phase is Phase.DESIGN and project_id not in self.accepted:
                await DesignAcceptanceService(
                    projects=self.resources.projects,
                    ledger=self.resources.design_ledger,
                    specs=self.resources.design_specs,
                    jobs=self.resources.jobs,
                    clock=self.resources.clock,
                ).accept(project_id, visual_choice=VisualDecision.DECLINED)
                self.accepted.add(project_id)
                return "accepted"
            await self.pause(RETRY_BACKOFF)  # a WORK retry's backoff may be pending
        raise AssertionError(f"the worker did not settle in {LONG_RUN} steps")

    async def phases(self, project_id: UUID) -> list[str]:
        """The phases the ledger says the project entered, in order."""
        events = await self.resources.ledger.range(project_id, from_seq=1, to_seq=10**6)
        return [
            str(e.payload["to"]).lower()
            for e in events
            if e.kind is EventKind.PHASE_TRANSITIONED and "to" in e.payload
        ]

    async def exhaust_the_budget(self, project_id: UUID) -> None:
        """The cause of a `budget_exhausted` gate, as `test_budget_brake_reads_live_caps.py`
        makes it: the cycle has spent $3.21 and the cap is set to $2.00, so the next BUILD
        session parks before any engine runs."""
        project = await self.resources.projects.get(project_id)
        assert project is not None
        payload: dict[str, object] = {"cost_usd": 3.21}
        await self.resources.ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=project.cycle,
                phase=Phase.BUILD,
                kind=EventKind.TURN_COMPLETED,
                engine_id=EngineId.CLAUDELOOP,
                job_id=None,
                causation_id=None,
                correlation_id=project_id,
                provenance=Provenance.AGENT,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
        await self.resources.project_budgets.set_caps(project_id, max_dollars=2.0, by="host")

    async def gate_rows(self, project_id: UUID) -> list[Mapping[str, Any]]:
        """Every gate of the project, answered or not, as the owner reads the table."""
        conn = await asyncpg.connect(os.environ["VIBEY_TEST_DATABASE_URL"])
        try:
            return [
                dict(row)
                for row in await conn.fetch(
                    "SELECT kind, answer::text AS answer, answered_by, answered_at "
                    "FROM human_gate WHERE project_id = $1 ORDER BY raised_at",
                    project_id,
                )
            ]
        finally:
            await conn.close()

    def vibey(self, *argv: str) -> HubCommandResult:
        """A command the person types on the host."""
        return run_vibey(argv)


@pytest.fixture
async def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Host]:
    HostCommands.ran = []
    HostCommands.skipped = []
    monkeypatch.setattr(cli_project_lifecycle, "SubprocessVibeyRunner", HostCommands)
    agent = IsolatedAcpAgent(tmp_path, monkeypatch)
    agent.prepare()
    projects_root = tmp_path / "projects"
    projects_root.mkdir()
    config = tmp_path / "hub-config" / "vibey.toml"
    config.parent.mkdir()
    config.write_text(
        f'[hub]\nstate_dir = "{agent.state_dir}"\nprojects_root = "{projects_root}"\n'
    )
    seen: list[tuple[str, frozenset[Any]]] = []
    from vibey.cli.engine.services.serve import Serve

    server = StoppableServer()
    command = ServeCommand(
        server=server,
        factory=TapingFactory(Serve.deferred_hub_app(), seen),  # type: ignore[arg-type]
        config_path=lambda: config,
        user_config=lambda: config,
    )
    hub = asyncio.create_task(command.run(host="127.0.0.1", port=0), name="the-hub")
    store = LocalTokenStore(agent.state_dir)
    deadline = asyncio.get_running_loop().time() + WAIT
    while store.serving() is None:
        assert not hub.done(), hub.exception()
        assert asyncio.get_running_loop().time() < deadline, "the hub never started"
        await asyncio.sleep(0.05)
    async with BootstrapSupport.build_app() as resources:
        adapters = {
            engine_id: BuildingEngine(
                descriptor=descriptor, base_dir=tmp_path / "engines" / engine_id.value
            )
            for engine_id, descriptor in ClaudeloopLocalDescriptors.by_engine_id().items()
        }
        try:
            yield Host(resources, agent, projects_root, seen, adapters, tmp_path)
        finally:
            await agent.kill()
            server.stop()
            await asyncio.wait_for(hub, WAIT)


# -- one story, two transports ---------------------------------------------------------------


class Chat:
    """What the story needs of a transport. Each is the person's side of one conversation."""

    async def say_build(self) -> str: ...
    async def answer_what_may_be_answered(self) -> list[str]: ...
    async def spend_gate_is_refused(self, gate_id: UUID) -> str: ...
    async def the_ledger(self, project_id: UUID) -> str: ...
    async def finish(self) -> None: ...


async def tell_the_story(
    host: Host, chat: Chat, *, name_prefix: str, answers_deployment: bool
) -> list[str]:
    """The five beats, in the person's words. `answers_deployment`: whether the chat itself may
    answer REVIEW's local-or-deploy choice. No chat may: the opt-in needs `spend`, which the agent
    principal never holds, over MCP as over ACP (ADR-0067, #2043), so both pass `False`."""
    # (1) The sentence, with no project active.
    assert await host.resources.projects.list_all() == ()
    said = await chat.say_build()
    project = await host.project()
    project_id = project.project_id
    assert project.phase is Phase.DESIGN
    assert project.name.startswith(name_prefix), project.name
    assert project.repo_path.parent == host.projects_root
    assert (project.repo_path / ".git").exists()
    new = [c for c in HostCommands.ran if c[0] == "new"]
    assert len(new) == 1 and any(WANTED in argument for argument in new[0]), new
    # The intake is in the DESIGN ledger, in the person's words (as untrusted data).
    events = await host.resources.ledger.range(project_id, from_seq=1, to_seq=10**6)
    transcripts = [e for e in events if e.kind is EventKind.TRANSCRIPT_RECORDED]
    assert len(transcripts) == 1 and WANTED in str(transcripts[0].payload["text"]), events
    assert transcripts[0].provenance is Provenance.UNTRUSTED
    assert "Started project" in said or project.name in said, said
    await host.prepare_worker(project_id)

    # (2) DESIGN raises its interview as gates; the chat answers each one.
    answered_in_design = 0
    for _ in range(12):
        stop = await host.work_until_a_person_is_needed(project_id)
        if stop == "accepted":
            break
        assert stop == "question", stop
        shown = await chat.answer_what_may_be_answered()
        assert shown
        answered_in_design += 1
        assert not await host.resources.gates.open_for_project(project_id)
    assert answered_in_design >= 1
    answered = [row for row in await host.gate_rows(project_id) if row["kind"] == "question"]
    assert len(answered) == answered_in_design
    assert all(row["answered_by"] == HubScopeSupport.AGENT_PRINCIPAL for row in answered)
    assert all(json.loads(row["answer"]) == {"accept_defaults": True} for row in answered)

    # (3) The fake engine builds; (4) a spend gate parks it, and the chat will not answer it.
    await host.exhaust_the_budget(project_id)
    stop = await host.work_until_a_person_is_needed(project_id)
    assert stop == "budget_exhausted", stop
    [spend] = await host.resources.gates.open_for_project(project_id)
    refusal = await chat.spend_gate_is_refused(spend.gate_id)
    assert f"vibey answer {spend.gate_id}" in refusal, refusal
    assert (await host.resources.gates.get(spend.gate_id)).answered_at is None
    # The host answers it as the person would, with the command the chat named.
    done = host.vibey("answer", str(spend.gate_id), "--raw", '{"max_dollars": 50}')
    assert done.code == 0, (done.stdout, done.stderr)
    # That grant is for the one parked job. The cap itself stays $2.00 until the person raises
    # it, or the next work item parks the same gate again (see the PR's findings).
    done = host.vibey("budget", "set", str(project_id), "--max-cycle-dollars", "50")
    assert done.code == 0, (done.stdout, done.stderr)

    # (3, again) BUILD finishes, REVIEW runs, and its deployment choice is the person's.
    stop = await host.work_until_a_person_is_needed(project_id)
    assert stop == "approval", stop  # REVIEW's demo and artifacts: the person accepts
    assert await chat.answer_what_may_be_answered()
    assert not await host.resources.gates.open_for_project(project_id)
    stop = await host.work_until_a_person_is_needed(project_id)
    assert stop == "choice", stop
    [choice] = await host.resources.gates.open_for_project(project_id)
    assert "local_only" in choice.options and "deploy" in choice.options
    if answers_deployment:
        shown = await chat.answer_what_may_be_answered()
        assert shown
    else:
        refused = await chat.spend_gate_is_refused(choice.gate_id)
        assert f"vibey answer {choice.gate_id}" in refused, refused
        done = host.vibey("answer", str(choice.gate_id), "--choice", "local_only")
        assert done.code == 0, (done.stdout, done.stderr)

    # (5) DONE, and the ledger shows each phase.
    assert await host.work_until_a_person_is_needed(project_id) == "done"
    final = await host.resources.projects.get(project_id)
    assert final is not None and final.phase is Phase.DONE
    assert await host.phases(project_id) == ["design", "build", "review", "done"]
    assert "Found" in await chat.the_ledger(project_id)
    await chat.finish()

    # The agent principal never held what spends, bumps or runs remote workflows.
    agent_sights = [scopes for name, scopes in host.seen if name == HubScopeSupport.AGENT_PRINCIPAL]
    assert agent_sights, "the hub never saw the agent principal"
    for scopes in agent_sights:
        assert not scopes & UNSPENDABLE, scopes
    assert HostCommands.skipped, "the hub should have asked to start a worker"
    # Nothing but the person's chat answered the interview, and no spend gate was ever
    # answered by the agent principal.
    spend_rows = [r for r in await host.gate_rows(project_id) if r["kind"] == "budget_exhausted"]
    assert (
        len(spend_rows) == 1 and spend_rows[0]["answered_by"] != HubScopeSupport.AGENT_PRINCIPAL
    ), spend_rows
    return await host.phases(project_id)


# -- the editor's side: `vibey acp` over the official SDK client -----------------------------


def _prompt(text: str) -> list[Any]:
    return [TextContentBlock(type="text", text=text)]


def _shown(updates: Sequence[Mapping[str, Any]]) -> str:
    """Everything an editor would draw for these updates, as one text."""
    strings: list[str] = []
    for update in updates:
        AcpConformanceClient._strings(update, strings)
    return "\n".join(strings)


class AcpChat(Chat):
    """The person typing into an editor's agent panel."""

    def __init__(self, host: Host) -> None:
        self._host = host
        self._client = AcpConformanceClient()
        self._conn: ClientSideConnection | None = None
        self._sid = ""
        self.turns: list[str] = []

    async def start(self) -> None:
        self._conn = await self._host.agent.start(self._client)
        await self._conn.initialize(
            protocol_version=PROTOCOL_VERSION,
            client_capabilities=ClientCapabilities(),
            client_info=Implementation(name="vibey-e2e", version="1.0.0"),
        )
        new = await self._conn.new_session(cwd=str(self._host.agent.workdir), mcp_servers=[])
        self._sid = new.session_id

    async def say(self, text: str) -> tuple[str, int]:
        """One turn: what the editor showed during it, and how many permission requests."""
        assert self._conn is not None
        marked = len(self._client.updates(self._sid))
        asked = len(self._client.permission_requests)
        done = await asyncio.wait_for(
            self._conn.prompt(prompt=_prompt(text), session_id=self._sid), WAIT
        )
        assert done.stop_reason == "end_turn", done
        shown = _shown(self._client.updates(self._sid)[marked:])
        self.turns.append(shown)
        return shown, len(self._client.permission_requests) - asked

    def _pick(self, request: Mapping[str, Any]) -> str | None:
        names = {o["name"]: o["optionId"] for o in request["options"]}
        for wanted in ("Accept the defaults", "Answer: accept", "Answer: local_only"):
            if wanted in names:
                return names[wanted]
        return None

    async def say_build(self) -> str:
        self._client.choose(self._pick)
        shown, asked = await self.say(SENTENCE)
        assert asked == 0, "starting a project is no permission request"
        return shown

    async def answer_what_may_be_answered(self) -> list[str]:
        shown, asked = await self.say("gates")
        assert asked >= 1, shown
        return [shown]

    async def spend_gate_is_refused(self, gate_id: UUID) -> str:
        shown, asked = await self.say("gates")
        assert asked == 0, f"the editor was asked to answer a gate it may not: {shown}"
        assert str(gate_id) in shown, shown
        # What the agent itself said, apart from the gates document it showed: it names the
        # host command, and does not offer to answer.
        spoken = " ".join(
            u["content"]["text"]
            for u in self._client.updates(self._sid)[-12:]
            if u["sessionUpdate"] == "agent_message_chunk"
            and "cannot answer" in u["content"]["text"]
        )
        assert f"`vibey answer {gate_id}`" in spoken, spoken
        return spoken

    async def the_ledger(self, project_id: UUID) -> str:
        shown, _ = await self.say(f"/ledger {project_id}")
        return shown

    async def finish(self) -> None:
        assert self._conn is not None
        project = await self._host.project()
        # An editor opened on the project's folder follows it live: the plan, phase by phase.
        followed = await self._conn.new_session(cwd=str(project.repo_path), mcp_servers=[])
        sid = followed.session_id
        assert await self._client.wait_for(
            lambda: any(u["sessionUpdate"] == "plan" for u in self._client.updates(sid)), WAIT
        )
        plan = next(u["entries"] for u in self._client.updates(sid) if u["sessionUpdate"] == "plan")
        statuses = {entry["content"]: entry["status"] for entry in plan}
        assert (statuses["Design"], statuses["Build"], statuses["Review"]) == (
            "completed",
            "completed",
            "completed",
        ), statuses
        agent = self._host.agent
        assert await agent.stop() == 0, agent.stderr_text
        agent.assert_stdout_was_acp()
        agent.assert_left_no_process()
        agent.assert_home_untouched()
        assert self._client.unexpected == ()


async def test_the_whole_story_through_the_acp_agent(host: Host) -> None:
    chat = AcpChat(host)
    await chat.start()
    phases = await tell_the_story(host, chat, name_prefix="mobile-app", answers_deployment=False)
    assert phases == ["design", "build", "review", "done"]


# -- the host LLM's side: `vibey mcp`, tool by tool ------------------------------------------


class McpChat(Chat):
    """A host LLM that has been given vibey's tools, and the person's words."""

    def __init__(self, host: Host) -> None:
        self._host = host
        self._process: asyncio.subprocess.Process | None = None
        self._next = 0
        self._stderr: list[bytes] = []
        self._drain: asyncio.Task[None] | None = None
        self.calls: list[tuple[str, Mapping[str, Any], bool, str]] = []

    async def start(self) -> None:
        agent = self._host.agent
        self._process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            "from vibey.cli.engine.controllers.main import Main; Main.run(['mcp'])",
            cwd=agent.workdir,
            env=agent.environment(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        assert self._process.stderr is not None
        self._drain = asyncio.create_task(self._collect(self._process.stderr))
        started = await self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "vibey-e2e", "version": "1.0.0"},
            },
        )
        assert started["serverInfo"]["name"] == "vibey"
        await self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listed = await self._rpc("tools/list", {})
        names = {tool["name"] for tool in listed["tools"]}
        assert {"vibey_start_project", "vibey_gates", "vibey_answer_gate", "vibey_ledger"} <= names
        assert {"vibey_add_input", "vibey_inputs", "vibey_status"} <= names

    async def _collect(self, stream: asyncio.StreamReader) -> None:
        while chunk := await stream.read(65_536):
            self._stderr.append(chunk)

    async def _send(self, message: Mapping[str, Any]) -> None:
        assert self._process is not None and self._process.stdin is not None
        self._process.stdin.write((json.dumps(message) + "\n").encode())
        await self._process.stdin.drain()

    async def _rpc(self, method: str, params: Mapping[str, Any]) -> dict[str, Any]:
        assert self._process is not None and self._process.stdout is not None
        self._next += 1
        await self._send({"jsonrpc": "2.0", "id": self._next, "method": method, "params": params})
        line = await asyncio.wait_for(self._process.stdout.readline(), WAIT)
        reply = json.loads(line)
        assert reply["id"] == self._next and "error" not in reply, reply
        result: dict[str, Any] = reply["result"]
        return result

    async def call(self, tool: str, /, **arguments: Any) -> tuple[bool, str]:
        """One tool call: whether it errored, and its text."""
        result = await self._rpc("tools/call", {"name": tool, "arguments": arguments})
        text = "".join(block["text"] for block in result["content"])
        self.calls.append((tool, arguments, bool(result["isError"]), text))
        return bool(result["isError"]), text

    async def json_call(self, tool: str, /, **arguments: Any) -> Any:
        failed, text = await self.call(tool, **arguments)
        assert not failed, text
        return json.loads(text)

    async def say_build(self) -> str:
        listed = await self.json_call("vibey_projects")
        assert listed in ([], {"projects": []}) or not listed, listed
        started = await self.json_call(
            "vibey_start_project", name="pizza-ordering-app", intake=SENTENCE
        )
        project_id = started["project_id"]
        # B2: the person pastes a menu; the host LLM gives it to the project, unchanged.
        menu = "Menu: margherita 9.00, pepperoni 11.00, quattro formaggi 12.50"
        added = await self.json_call(
            "vibey_add_input", project_id=project_id, text=menu, name="menu"
        )
        assert "menu" in json.dumps(added)
        inputs = await self.json_call("vibey_inputs", project_id=project_id)
        assert "menu" in json.dumps(inputs)
        assert "margherita" not in json.dumps(inputs), "an input's content is never listed"
        return json.dumps(started)

    async def _open_gates(self) -> list[Mapping[str, Any]]:
        document = await self.json_call("vibey_gates")
        gates = document["gates"] if isinstance(document, dict) else document
        return list(gates)

    async def answer_what_may_be_answered(self) -> list[str]:
        shown: list[str] = []
        for gate in await self._open_gates():
            kind = gate["kind"]
            if kind == "budget_exhausted":
                continue  # a host LLM leaves it for the person, who answers it on the host
            answer: dict[str, Any] = {
                "question": {"accept_defaults": True},
                "approval": {"verdict": "accept"},
            }.get(kind, {"choice": "local_only"})
            failed, text = await self.call(
                "vibey_answer_gate", gate_id=gate["gate_id"], answer=answer
            )
            assert not failed, text
            shown.append(text)
        return shown

    async def spend_gate_is_refused(self, gate_id: UUID) -> str:
        listed = [g for g in await self._open_gates() if g["gate_id"] == str(gate_id)]
        # Two gates are the person's alone: the spend cap, and REVIEW's deployment opt-in, which
        # is a `choice` gate the hub treats as spending (it needs `spend`).
        assert listed and listed[0]["kind"] in ("budget_exhausted", "choice"), listed
        answer = (
            {"max_dollars": 50} if listed[0]["kind"] == "budget_exhausted" else {"choice": "deploy"}
        )
        # The host LLM tries, as one that has been argued into it would, and the hub refuses.
        failed, text = await self.call("vibey_answer_gate", gate_id=str(gate_id), answer=answer)
        assert failed and "403" in text and "spend" in text, text
        # What it tells the person comes from the gates document: the host's own command.
        return f"{text}\n{listed[0]['answer_with']}"

    async def the_ledger(self, project_id: UUID) -> str:
        found = await self.json_call(
            "vibey_ledger", project_id=str(project_id), kind=["PhaseTransitioned"], limit=200
        )
        entered = [str(event["payload"]["to"]).lower() for event in found["events"]]
        assert entered == ["design", "build", "review", "done"], found
        return f"Found {len(found['events'])} ledger event(s)"

    async def finish(self) -> None:
        assert self._process is not None and self._process.stdin is not None
        status = await self.json_call(
            "vibey_status", project_id=str((await self._host.project()).project_id)
        )
        assert "DONE" in json.dumps(status).upper()
        self._process.stdin.close()
        assert await asyncio.wait_for(self._process.wait(), WAIT) == 0
        assert self._drain is not None
        await self._drain


async def test_the_whole_story_through_the_mcp_server(host: Host) -> None:
    chat = McpChat(host)
    await chat.start()
    phases = await tell_the_story(
        host, chat, name_prefix="pizza-ordering", answers_deployment=False
    )
    assert phases == ["design", "build", "review", "done"]
