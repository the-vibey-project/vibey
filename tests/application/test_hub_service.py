# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's use cases: authorise first, delegate to the existing services, render.

Every collaborator is a small fake that records what it was asked, so each test says
two things: what a principal with given scopes may do, and that the hub asked the
service the CLI uses -- never a query of its own.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.hub_service import HubService
from vibey.application.engine.services.interfaces.hub_documents_interface import (
    HubDocumentsInterface,
)
from vibey.application.engine.services.interfaces.hub_probes_interface import HubProbesInterface
from vibey.application.engine.services.interfaces.hub_service_interface import HubServiceInterface
from vibey.application.engine.services.interfaces.project_lifecycle_interface import (
    ProjectLifecycleInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

AT = datetime(2026, 9, 25, 12, 0, tzinfo=UTC)
EVERYTHING = HubPrincipal(name="host", scopes=frozenset(HubScope))
NOTHING = HubPrincipal(name="stranger")


def _project(name: str = "greeter") -> ProjectRecord:
    return ProjectRecord(
        project_id=uuid4(),
        name=name,
        repo_path=Path("/repo"),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=3,
        config={},
        created_at=AT,
        updated_at=AT,
    )


def _gate(project: ProjectRecord, kind: str = "approval") -> HumanGateRecord:
    return HumanGateRecord(
        gate_id=uuid4(),
        project_id=project.project_id,
        job_id=None,
        kind=kind,
        prompt="ok?",
        options=(),
        default_answer=None,
        answer=None,
        raised_at=AT,
        timeout_at=None,
        answered_at=None,
        answered_by=None,
    )


@dataclass
class World:
    """Every fake the service reads, and a log of what was asked of each."""

    projects: list[ProjectRecord] = field(default_factory=list)
    gates: list[HumanGateRecord] = field(default_factory=list)
    closed: list[HumanGateRecord] = field(default_factory=list)
    asked: list[tuple[str, Any]] = field(default_factory=list)

    # ProjectReader
    async def get(self, project_id: UUID) -> ProjectRecord | None:
        return next((p for p in self.projects if p.project_id == project_id), None)

    async def get_latest(self) -> ProjectRecord | None:  # pragma: no cover - unused seam
        return self.projects[0] if self.projects else None

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        return tuple(self.projects)

    # HumanGateRepository (the reads the hub makes)
    async def open_all(self) -> tuple[HumanGateRecord, ...]:
        return tuple(self.gates)

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        return tuple(g for g in self.gates if g.project_id == project_id)

    # GateLookup: every gate ever raised, open or answered.
    async def get_gate(self, gate_id: UUID) -> HumanGateRecord | None:
        return next((g for g in self.gates + self.closed if g.gate_id == gate_id), None)


class Lookup:
    def __init__(self, world: World) -> None:
        self._world = world

    async def get(self, gate_id: UUID) -> HumanGateRecord | None:
        return await self._world.get_gate(gate_id)


class Answers:
    def __init__(self, world: World) -> None:
        self._world = world

    async def answer(
        self,
        gate_id: UUID,
        answer: Mapping[str, object],
        *,
        by: str | None = None,
        request_id: str | None = None,
    ) -> GateAnswerOutcome:
        self._world.asked.append(("answer", (gate_id, dict(answer), by, request_id)))
        gate = next(g for g in self._world.gates if g.gate_id == gate_id)
        return GateAnswerOutcome(record=gate)

    def derived_request_id(  # pragma: no cover - unused seam
        self, source: str, gate_id: UUID, answer: Mapping[str, object]
    ) -> str:
        return "derived"


class Budgets:
    def __init__(self, world: World) -> None:
        self._world = world

    async def show(self, project_id: UUID) -> Any:
        self._world.asked.append(("budget", project_id))
        return "budget"

    async def show_all(self) -> Any:  # pragma: no cover - unused seam
        return ()

    async def set_caps(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError("the hub never changes a cap")

    async def clear_caps(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError("the hub never changes a cap")


class Queue:
    def __init__(self, world: World) -> None:
        self._world = world

    async def bump(self, project_id: UUID, job_id: UUID, *, source: str | None = None) -> Any:
        self._world.asked.append(("bump", (project_id, job_id, source)))
        return "change"

    async def unbump(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError

    async def enqueue(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError

    async def queue(self, project_id: UUID) -> Any:
        self._world.asked.append(("queue", project_id))
        return ()


class Ledger:
    def __init__(self, world: World) -> None:
        self._world = world

    async def search(self, project_id: UUID, query: Any) -> Any:
        self._world.asked.append(("search", query))
        return "result"


class Range:
    def __init__(self, world: World) -> None:
        self._world = world

    async def range(self, project_id: UUID, *, from_seq: int, to_seq: int) -> Any:
        self._world.asked.append(("range", (from_seq, to_seq)))
        return ()


class Documents:
    """Renders each record as a tagged tuple, so a test sees what was rendered."""

    def projects(self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]) -> Any:
        return ("projects", [p.name for p in projects], dict(open_gates))

    def gates(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> Any:
        return ("gates", [g.gate_id for g in gates], dict(names))

    def answered(self, outcome: GateAnswerOutcome) -> Any:
        return ("answered", outcome.record.gate_id)

    def budget(self, budget: Any) -> Any:
        return ("budget", budget)

    def queue(self, project_id: UUID, entries: Any) -> Any:
        return ("queue", project_id)

    def bumped(self, change: Any) -> Any:
        return ("bumped", change)

    def ledger(self, project_id: UUID, result: Any) -> Any:
        return ("ledger", result)

    def events(self, project_id: UUID, events: Any) -> Any:
        return ("events", project_id)


class Probes:
    async def status(self, project_id: UUID) -> Any:
        return ("status", project_id)

    def loops(self) -> Any:
        return ("loops",)

    def lanes(self) -> Any:
        return ("lanes",)

    async def doctor(self) -> Any:
        return ("doctor",)

    def lane_tail(self, events_path: str, after: int) -> Any:
        return ("tail", events_path, after)


class Lifecycle:
    """Records what the hub asked the host to do with a project, and answers as vibey would."""

    def __init__(self, world: World) -> None:
        self._world = world

    async def create(
        self,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        no_deploy: bool = False,
    ) -> Mapping[str, object]:
        self._world.asked.append(("create", (name, intake)))
        if no_deploy:
            self._world.asked.append(("no_deploy", name))
        if build or checks or plan is not None:
            self._world.asked.append(("direct", (build, tuple(checks), plan)))
        return {"project_id": "p", "name": name, "outcome": "design job j"}

    async def skip_design(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        by: str,
    ) -> Mapping[str, object]:
        self._world.asked.append(("skip_design", (project_id, tuple(checks), plan, by)))
        return {"message": "design skipped"}

    async def start_work(self, project_id: UUID) -> Mapping[str, object]:
        self._world.asked.append(("start_work", project_id))
        return {"message": "started"}

    async def pause_work(self, project_id: UUID) -> Mapping[str, object]:
        self._world.asked.append(("pause_work", project_id))
        return {"message": "paused"}

    async def abandon(
        self, project_id: UUID, reason: str, *, by: str, dry_run: bool
    ) -> Mapping[str, object]:
        self._world.asked.append(("abandon", (project_id, reason, by, dry_run)))
        return {"dry_run": dry_run}


def _service(world: World, *, device_commands: bool = False) -> HubService:
    return HubService(
        projects=world,
        gates=world,  # type: ignore[arg-type]  # the reads the hub makes, nothing more
        gate_lookup=Lookup(world),
        gate_answers=Answers(world),
        budgets=Budgets(world),
        queue=Queue(world),
        ledger=Ledger(world),
        ledger_range=Range(world),
        documents=Documents(),
        probes=Probes(),
        lifecycle=Lifecycle(world),
        device_commands=device_commands,
    )


def test_the_service_and_its_collaborators_meet_their_declared_seams() -> None:
    world = World()
    assert isinstance(_service(world), HubServiceInterface)
    assert isinstance(Documents(), HubDocumentsInterface)
    assert isinstance(Probes(), HubProbesInterface)
    assert isinstance(Lifecycle(world), ProjectLifecycleInterface)


async def test_projects_counts_each_projects_open_gates() -> None:
    world = World()
    one, two = _project("one"), _project("two")
    world.projects = [one, two]
    world.gates = [_gate(one), _gate(one)]
    assert await _service(world).projects(EVERYTHING) == (
        "projects",
        ["one", "two"],
        {one.project_id: 2},
    )


async def test_gates_lists_every_projects_or_one_projects() -> None:
    world = World()
    one, two = _project("one"), _project("two")
    world.projects = [one, two]
    first, second = _gate(one), _gate(two)
    orphan = _gate(_project("gone"))
    world.gates = [first, second, orphan]
    service = _service(world)
    # A gate whose project is gone is not listed.
    assert await service.gates(EVERYTHING, None) == (
        "gates",
        [first.gate_id, second.gate_id],
        {one.project_id: "one", two.project_id: "two"},
    )
    assert await service.gates(EVERYTHING, two.project_id) == (
        "gates",
        [second.gate_id],
        {two.project_id: "two"},
    )


async def test_a_project_that_does_not_exist_is_unknown() -> None:
    service = _service(World())
    missing = uuid4()
    for call in (
        service.status(EVERYTHING, missing),
        service.gates(EVERYTHING, missing),
        service.budget(EVERYTHING, missing),
        service.queue(EVERYTHING, missing),
        service.bump(EVERYTHING, missing, uuid4()),
        service.ledger(EVERYTHING, missing, text=None, kinds=[], actor=None, limit=5),
    ):
        with pytest.raises(UnknownProject):
            await call


async def test_the_reads_delegate_and_render() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    service = _service(world)
    pid = project.project_id
    assert await service.status(EVERYTHING, pid) == ("status", pid)
    assert await service.budget(EVERYTHING, pid) == ("budget", "budget")
    assert await service.queue(EVERYTHING, pid) == ("queue", pid)
    assert service.loops(EVERYTHING) == ("loops",)
    assert service.lanes(EVERYTHING) == ("lanes",)
    assert await service.doctor(EVERYTHING) == ("doctor",)
    assert ("budget", pid) in world.asked and ("queue", pid) in world.asked


async def test_a_ledger_search_builds_the_domains_query() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    document = await _service(world).ledger(
        EVERYTHING,
        project.project_id,
        text="needle",
        kinds=["GateAnswered"],
        actor="vibey",
        limit=7,
    )
    assert document == ("ledger", "result")
    [(_, query)] = [entry for entry in world.asked if entry[0] == "search"]
    assert query.text == "needle" and query.limit == 7
    assert query.kinds == frozenset({EventKind.GATE_ANSWERED})
    assert query.actor is not None


async def test_a_bump_is_requested_as_the_declared_hub_source() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    job = uuid4()
    assert await _service(world).bump(EVERYTHING, project.project_id, job) == ("bumped", "change")
    assert ("bump", (project.project_id, job, HubService.HUB_QUEUE_SOURCE)) in world.asked


async def test_an_answer_is_recorded_under_the_principals_name() -> None:
    world = World()
    project = _project()
    gate = _gate(project)
    world.projects, world.gates = [project], [gate]
    phone = HubPrincipal(name="device:phone", scopes=frozenset({HubScope.ANSWER}))
    document = await _service(world).answer_gate(
        phone, gate.gate_id, {"verdict": "accept"}, request_id="r-1"
    )
    assert document == ("answered", gate.gate_id)
    assert ("answer", (gate.gate_id, {"verdict": "accept"}, "device:phone", "r-1")) in world.asked


async def test_a_spending_gate_needs_spend_as_well_as_answer() -> None:
    world = World()
    project = _project()
    gate = _gate(project, kind="budget_exhausted")
    world.projects, world.gates = [project], [gate]
    service = _service(world)
    answerer = HubPrincipal(name="device:phone", scopes=frozenset({HubScope.ANSWER}))
    with pytest.raises(HubForbidden):
        await service.answer_gate(answerer, gate.gate_id, {"choice": "resume"}, request_id=None)
    assert not [entry for entry in world.asked if entry[0] == "answer"]
    spender = HubPrincipal(name="device:phone", scopes=frozenset({HubScope.ANSWER, HubScope.SPEND}))
    assert await service.answer_gate(
        spender, gate.gate_id, {"choice": "resume"}, request_id=None
    ) == ("answered", gate.gate_id)


async def test_the_deployment_opt_in_needs_spend_though_it_is_a_choice_gate() -> None:
    """An agent holding `answer` alone must not be able to opt a project into provisioning
    real infrastructure over MCP: the opt-in is a generic `choice` gate, so its options
    (`local_only`, `deploy`) are what mark it as one that spends."""
    world = World()
    project = _project()
    gate = replace(_gate(project, kind="choice"), options=HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS)
    world.projects, world.gates = [project], [gate]
    service = _service(world)
    agent = HubPrincipal(name="agent", scopes=frozenset({HubScope.ANSWER, HubScope.RUN}))
    with pytest.raises(HubForbidden):
        await service.answer_gate(agent, gate.gate_id, {"choice": "deploy"}, request_id=None)
    assert not [entry for entry in world.asked if entry[0] == "answer"]
    host = HubPrincipal(name="host", scopes=frozenset({HubScope.ANSWER, HubScope.SPEND}))
    assert await service.answer_gate(
        host, gate.gate_id, {"choice": "local_only"}, request_id=None
    ) == ("answered", gate.gate_id)


async def test_a_gate_that_does_not_exist_is_unknown() -> None:
    with pytest.raises(UnknownGate):
        await _service(World()).answer_gate(
            EVERYTHING, uuid4(), {"verdict": "accept"}, request_id="r-1"
        )


async def test_a_replay_of_a_spending_gate_still_needs_spend() -> None:
    """The kind is read by id whatever the gate's state: an answered spending gate with a
    request id is authorised exactly as an open one (review of #1155)."""
    world = World()
    project = _project()
    answered = _gate(project, kind="budget_exhausted")
    world.projects, world.closed = [project], [answered]
    answerer = HubPrincipal(name="device:phone", scopes=frozenset({HubScope.ANSWER}))
    with pytest.raises(HubForbidden):
        await _service(world).answer_gate(
            answerer, answered.gate_id, {"choice": "resume"}, request_id="r-1"
        )
    assert world.asked == []


async def test_nothing_is_permitted_by_default() -> None:
    world = World()
    project = _project()
    gate = _gate(project)
    world.projects, world.gates = [project], [gate]
    service = _service(world)
    pid = project.project_id
    for call in (
        service.projects(NOTHING),
        service.status(NOTHING, pid),
        service.gates(NOTHING, None),
        service.answer_gate(NOTHING, gate.gate_id, {"verdict": "accept"}, request_id=None),
        service.budget(NOTHING, pid),
        service.queue(NOTHING, pid),
        service.bump(NOTHING, pid, uuid4()),
        service.ledger(NOTHING, pid, text=None, kinds=[], actor=None, limit=5),
        service.doctor(NOTHING),
    ):
        with pytest.raises(HubForbidden):
            await call
    for sync in (service.loops, service.lanes):
        with pytest.raises(HubForbidden):
            sync(NOTHING)
    assert world.asked == []


async def test_view_cannot_answer_or_bump() -> None:
    world = World()
    project = _project()
    gate = _gate(project)
    world.projects, world.gates = [project], [gate]
    service = _service(world)
    viewer = HubPrincipal(name="device:tv", scopes=frozenset({HubScope.VIEW}))
    with pytest.raises(HubForbidden):
        await service.answer_gate(viewer, gate.gate_id, {"verdict": "accept"}, request_id=None)
    with pytest.raises(HubForbidden):
        await service.bump(viewer, project.project_id, uuid4())
    assert world.asked == []


async def test_the_live_feed_reads_by_position_after_the_last_seq() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    service = _service(world)
    assert await service.ledger_after(EVERYTHING, project.project_id, after=41, limit=10) == (
        "events",
        project.project_id,
    )
    assert ("range", (42, 51)) in world.asked
    assert service.lane_tail(EVERYTHING, "/x/events.jsonl", 7) == ("tail", "/x/events.jsonl", 7)
    with pytest.raises(HubForbidden):
        await service.ledger_after(NOTHING, project.project_id, after=0, limit=1)
    with pytest.raises(HubForbidden):
        service.lane_tail(NOTHING, "/x", 0)
    with pytest.raises(UnknownProject):
        await service.ledger_after(EVERYTHING, uuid4(), after=0, limit=1)


RUNNER = HubPrincipal(name="device:phone", scopes=frozenset({HubScope.VIEW, HubScope.RUN}))


async def test_a_device_with_run_starts_a_project_from_a_name_and_an_intake() -> None:
    world = World()
    document = await _service(world).create_project(RUNNER, "greeter", "  a greeting page  ")
    assert document == {"project_id": "p", "name": "greeter", "outcome": "design job j"}
    assert world.asked == [("create", ("greeter", "a greeting page"))]


@pytest.mark.parametrize(
    "name", ["", ".hidden", "-flag", "has space", "a/b", "..", "x" * 65, "name\n", "über"]
)
async def test_a_project_name_that_could_name_a_path_or_a_flag_is_refused(name: str) -> None:
    world = World()
    with pytest.raises(LifecycleInvalid, match="project name"):
        await _service(world).create_project(RUNNER, name, "")
    assert world.asked == []


async def test_an_intake_longer_than_the_cap_is_refused() -> None:
    world = World()
    await _service(world).create_project(RUNNER, "ok", "x" * HubService.MAX_INTAKE)
    with pytest.raises(LifecycleInvalid, match=str(HubService.MAX_INTAKE)):
        await _service(world).create_project(RUNNER, "ok", "x" * (HubService.MAX_INTAKE + 1))


async def test_pause_and_start_act_on_a_project_that_exists_and_no_other() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    service = _service(world)
    assert await service.start_work(RUNNER, project.project_id) == {"message": "started"}
    assert await service.pause_work(RUNNER, project.project_id) == {"message": "paused"}
    assert [name for name, _ in world.asked] == ["start_work", "pause_work"]
    with pytest.raises(UnknownProject):
        await service.pause_work(RUNNER, uuid4())
    with pytest.raises(UnknownProject):
        await service.start_work(RUNNER, uuid4())


async def test_an_unwind_is_recorded_under_the_principals_name_with_its_reason() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    service = _service(world)
    await service.abandon_project(RUNNER, project.project_id, "  not needed  ", dry_run=True)
    await service.abandon_project(RUNNER, project.project_id, "not needed", dry_run=False)
    assert world.asked == [
        ("abandon", (project.project_id, "not needed", "device:phone", True)),
        ("abandon", (project.project_id, "not needed", "device:phone", False)),
    ]
    with pytest.raises(UnknownProject):
        await service.abandon_project(RUNNER, uuid4(), "why", dry_run=False)


@pytest.mark.parametrize("reason", ["", "   ", "x" * (HubService.MAX_REASON + 1)])
async def test_an_unwind_needs_a_reason_of_a_sensible_length(reason: str) -> None:
    world = World()
    project = _project()
    world.projects = [project]
    with pytest.raises(LifecycleInvalid, match="say why"):
        await _service(world).abandon_project(RUNNER, project.project_id, reason, dry_run=False)
    assert world.asked == []


async def test_without_run_none_of_it_is_permitted_and_nothing_is_asked() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    service = _service(world)
    pid = project.project_id
    viewer = HubPrincipal(name="device:tv", scopes=frozenset({HubScope.VIEW, HubScope.ANSWER}))
    for who in (NOTHING, viewer):
        for call in (
            service.create_project(who, "greeter", ""),
            service.start_work(who, pid),
            service.pause_work(who, pid),
            service.abandon_project(who, pid, "why", dry_run=False),
        ):
            with pytest.raises(HubForbidden):
                await call
    assert world.asked == []


async def test_chat_executes_every_intent_and_enforces_scopes() -> None:
    world = World()
    project = _project("greeter")
    gate = _gate(project, kind="approval")
    spend_gate = _gate(project, kind="budget_exhausted")
    closed_gate = _gate(project, kind="approval")
    world.projects = [project]
    world.gates = [gate]
    world.closed = [closed_gate]
    service = _service(world)
    pid = project.project_id

    # Help turn (with and without view scope)
    help_turn = await service.chat(EVERYTHING, "/help", project_id=pid)
    assert isinstance(help_turn, Mapping)
    assert "Commands you can type" in str(help_turn["reply"])
    assert help_turn["project_id"] == str(pid)
    with pytest.raises(HubForbidden):
        await service.chat(NOTHING, "/help")

    # Projects, status, gates (all and project-scoped), budget, queue, ledger, loops, lanes, doctor
    assert (await service.chat(EVERYTHING, "/projects"))["tool_calls"][0][
        "name"
    ] == "vibey_projects"
    assert (await service.chat(EVERYTHING, "/status", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_status"
    assert (await service.chat(EVERYTHING, "/gates"))["tool_calls"][0]["name"] == "vibey_gates"
    assert (await service.chat(EVERYTHING, f"/gates {pid}"))["tool_calls"][0][
        "name"
    ] == "vibey_gates"
    assert (await service.chat(EVERYTHING, "/budget", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_budget"
    assert (await service.chat(EVERYTHING, "/queue", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_queue"
    assert (await service.chat(EVERYTHING, "/ledger", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_ledger"
    assert (await service.chat(EVERYTHING, "/ledger hello", project_id=pid))["tool_calls"][0][
        "arguments"
    ] == {
        "project_id": str(pid),
        "text": "hello",
    }
    assert (await service.chat(EVERYTHING, "/loops"))["tool_calls"][0]["name"] == "vibey_loops"
    assert (await service.chat(EVERYTHING, "/lanes"))["tool_calls"][0]["name"] == "vibey_lanes"
    assert (await service.chat(EVERYTHING, "/doctor"))["tool_calls"][0]["name"] == "vibey_doctor"

    # Answer gate: open gate matched from open_gates
    ans_turn = await service.chat(
        EVERYTHING, f"/answer {gate.gate_id} accept", project_id=pid, request_id="r1"
    )
    assert ans_turn["tool_calls"][0]["name"] == "vibey_answer_gate"

    # Answer gate: principal without view scope (holds ANSWER only) so open_records is () and
    # intent.answer is None, forcing _run_chat_intent to look up the gate via _gate_lookup.
    answer_only = HubPrincipal(name="answerer", scopes=frozenset({HubScope.ANSWER}))
    ans_no_view = await service.chat(
        answer_only, f"/answer {gate.gate_id} accept", project_id=pid, request_id="r2"
    )
    assert ans_no_view["tool_calls"][0]["name"] == "vibey_answer_gate"
    assert ans_no_view["gates"] == []

    # Unknown gate when answer_only answers a nonexistent gate UUID
    with pytest.raises(UnknownGate):
        await service.chat(answer_only, f"/answer {uuid4()} accept")

    # Spend gate refused for agent / answer-only principal
    world.gates = [spend_gate]
    with pytest.raises(HubForbidden):
        await service.chat(answer_only, f"/answer {spend_gate.gate_id} 50")

    # Start project: non-UUID project_id in lifecycle response vs valid UUID project_id
    new_turn = await service.chat(EVERYTHING, "/new demo build a tool", project_id=pid)
    assert new_turn["tool_calls"][0]["name"] == "vibey_start_project"
    assert new_turn["project_id"] == str(pid)

    valid_new_pid = uuid4()
    world.projects.append(
        ProjectRecord(
            project_id=valid_new_pid,
            name="demo2",
            repo_path=Path("/repo2"),
            phase=Phase.DESIGN,
            cycle=1,
            max_cycles=3,
            config={},
            created_at=AT,
            updated_at=AT,
        )
    )

    class UuidLifecycle(Lifecycle):
        async def create(
            self,
            name: str,
            intake: str,
            *,
            build: bool = False,
            checks: Sequence[str] = (),
            plan: Mapping[str, object] | None = None,
            no_deploy: bool = False,
        ) -> Mapping[str, object]:
            return {"project_id": str(valid_new_pid), "name": name, "outcome": "design"}

    service_with_uuid = HubService(
        projects=world,
        gates=world,  # type: ignore[arg-type]
        gate_lookup=Lookup(world),
        gate_answers=Answers(world),
        budgets=Budgets(world),
        queue=Queue(world),
        ledger=Ledger(world),
        ledger_range=Range(world),
        documents=Documents(),
        probes=Probes(),
        lifecycle=UuidLifecycle(world),
    )
    created_turn = await service_with_uuid.chat(EVERYTHING, "/new demo2 build it")
    assert created_turn["project_id"] == str(valid_new_pid)

    # Start work, pause work, abandon project
    assert (await service.chat(EVERYTHING, "/start", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_start_work"
    assert (await service.chat(EVERYTHING, "/pause", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_pause_work"
    assert (await service.chat(EVERYTHING, "/abandon obsolete", project_id=pid))["tool_calls"][0][
        "name"
    ] == "vibey_abandon_project"


async def test_a_direct_start_and_a_skip_reach_the_host() -> None:
    world = World()
    project = _project("one")
    world.projects = [project]
    service = _service(world, device_commands=True)

    await service.create_project(EVERYTHING, "greeter", "a page", build=True, checks=["make"])
    await service.skip_design(EVERYTHING, project.project_id, plan={"items": []})

    assert ("direct", (True, ("make",), None)) in world.asked
    assert ("skip_design", (project.project_id, (), {"items": []}, "host")) in world.asked


async def test_a_direct_start_is_bounded_and_needs_the_run_scope() -> None:
    world = World()
    project = _project("one")
    world.projects = [project]
    service = _service(world, device_commands=True)

    for checks in (["x"] * 11, ["x" * 1_001], [" "]):
        with pytest.raises(LifecycleInvalid):
            await service.skip_design(EVERYTHING, project.project_id, checks=checks)
    with pytest.raises(LifecycleInvalid):
        await service.create_project(EVERYTHING, "p", "t", plan={"items": ["x" * 70_000]})
    with pytest.raises(Exception, match="run"):
        await service.skip_design(NOTHING, project.project_id)
    assert world.asked == []


async def test_the_chat_builds_and_skips() -> None:
    world = World()
    project = _project("one")
    world.projects = [project]
    service = _service(world)

    await service.chat(EVERYTHING, "/build greeter a page", project_id=None)
    await service.chat(EVERYTHING, "/build", project_id=project.project_id)

    assert ("direct", (True, (), None)) in world.asked
    assert ("skip_design", (project.project_id, (), None, "host")) in world.asked


async def test_a_device_names_no_command_unless_the_host_allows_it() -> None:
    world = World()
    project = _project("one")
    world.projects = [project]
    service = _service(world)

    for given in ({"checks": ["make"]}, {"plan": {"items": []}}):
        with pytest.raises(LifecycleUnavailable, match=r"\[hub\] device_commands"):
            await service.skip_design(EVERYTHING, project.project_id, **given)
        with pytest.raises(LifecycleUnavailable, match=r"\[hub\] device_commands"):
            await service.create_project(EVERYTHING, "p", "a page", **given)
    assert world.asked == []

    await service.create_project(EVERYTHING, "p", "a page", build=True)
    await service.skip_design(EVERYTHING, project.project_id)
    assert [name for name, _ in world.asked] == ["create", "direct", "skip_design"]


async def test_a_device_may_start_a_project_that_never_asks_about_deploying() -> None:
    """It names no command and only declines, so it needs no host setting."""
    world = World()
    service = _service(world)

    await service.create_project(EVERYTHING, "quiet", "a page", no_deploy=True)
    turn = await service.chat(EVERYTHING, "/build greeter --no-deploy a page", project_id=None)
    await service.create_project(EVERYTHING, "asking", "a page")

    assert [given for name, given in world.asked if name == "no_deploy"] == ["quiet", "greeter"]
    assert turn["tool_calls"][0]["arguments"] == {
        "name": "greeter",
        "intake": "a page",
        "build": True,
        "no_deploy": True,
    }
