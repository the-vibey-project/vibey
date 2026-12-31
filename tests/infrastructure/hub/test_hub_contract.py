# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every operation in the committed OpenAPI document, called and validated against it (#1583).

`docs/reference/hub-api.json` is the contract: a client is built from it. Here each of its
operations is sent a request, and the answer's status must be one the document declares and
its body must satisfy the schema declared for that status. The bodies come from the real
services and the real CLI presenters over in-memory records, so the shape checked is the shape
production sends. A route with no success schema, a route the document does not list, and a
listed operation no case here calls each fail."""

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from jsonschema import Draft202012Validator

from tests.application.test_hub_service import Answers, Lookup, World, _gate, _project
from tests.fakes.system import FakeClock
from tests.infrastructure.hub.test_hub_acp_sessions import Repository
from tests.infrastructure.hub.test_hub_input_routes import FakeInputs
from tests.infrastructure.hub.test_hub_web_routes import Audit, Fetch, Quiet, _opener
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.services.acp_session_service import AcpSessionService
from vibey.application.engine.services.hub_inputs_service import HubInputsService
from vibey.application.engine.services.hub_service import HubService
from vibey.application.engine.services.web_tools_service import WebToolsService
from vibey.cli.engine.services.abandon_presenter import AbandonPresenter
from vibey.cli.engine.services.cli_hub_documents import CliHubDocuments
from vibey.cli.engine.services.cli_hub_probes import CliHubProbes
from vibey.domain.engine.models.cap_history_entry import CapHistoryEntry
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.remote_state import RemoteState
from vibey.domain.engine.models.web_tool_settings import WebToolSettings
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.hub_binding import HubBinding
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.remote_command import RemoteCommand
from vibey.domain.engine.services.remote_status import RemoteStatus
from vibey.domain.engine.services.run_ownership import RunOwnership
from vibey.infrastructure.engine.controllers.cli_project_lifecycle import CliProjectLifecycle
from vibey.infrastructure.engine.controllers.device_registry import DeviceRegistry
from vibey.infrastructure.engine.controllers.hub_app_factory import HubAppFactory
from vibey.infrastructure.engine.controllers.hub_pairing import HubPairing
from vibey.infrastructure.engine.controllers.lane_scanner import LaneScanner
from vibey.infrastructure.engine.controllers.local_token_authenticator import (
    LocalTokenAuthenticator,
)
from vibey.infrastructure.engine.models.hub_response_schemas import HubResponseSchemas
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.lane_engine import LaneEngine
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.services.backup_notice import BackupNotice
from vibey.infrastructure.engine.services.hub_web_search import HubWebSearch

COMMITTED = Path(__file__).resolve().parents[3] / "docs" / "reference" / "hub-api.json"
DOCUMENT: dict[str, Any] = json.loads(COMMITTED.read_text(encoding="utf-8"))
OPERATIONS = sorted(
    (method, path) for path, methods in DOCUMENT["paths"].items() for method in methods
)

AT = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
TOKEN = "t0ken"
HOST = "127.0.0.1:8765"
AUTH = {"authorization": f"Bearer {TOKEN}", "host": HOST}
SESSION = "66666666-6666-4666-8666-666666666666"
RUN_KEY = b"k" * 32


OPERATION_IDS = {
    ("get", "/health/live"): "health_live",
    ("get", "/health/ready"): "health_ready",
    ("get", "/api/metrics"): "get_metrics",
    ("get", "/api/v1/projects"): "list_projects",
    ("post", "/api/v1/projects"): "create_project",
    ("post", "/api/v1/projects/{project_id}/build"): "skip_design",
    ("get", "/api/v1/projects/{project_id}/status"): "get_project_status",
    ("get", "/api/v1/digest"): "get_digest",
    ("get", "/api/v1/gates"): "list_gates",
    ("post", "/api/v1/gates/{gate_id}/answer"): "answer_gate",
    ("get", "/api/v1/projects/{project_id}/budget"): "get_budget",
    ("get", "/api/v1/projects/{project_id}/queue"): "list_queue",
    ("post", "/api/v1/projects/{project_id}/queue/{job_id}/bump"): "bump_job",
    ("post", "/api/v1/projects/{project_id}/work/start"): "start_work",
    ("post", "/api/v1/projects/{project_id}/work/pause"): "pause_work",
    ("post", "/api/v1/projects/{project_id}/abandon"): "abandon_project",
    ("get", "/api/v1/projects/{project_id}/ledger"): "search_ledger",
    ("get", "/api/v1/projects/{project_id}/ledger/after"): "read_ledger_after",
    ("get", "/api/v1/loops"): "list_loops",
    ("get", "/api/v1/lanes"): "list_lanes",
    ("get", "/api/v1/lanes/tail"): "tail_lane",
    ("get", "/api/v1/doctor"): "run_doctor",
    ("post", "/api/v1/chat/messages"): "send_chat_message",
    ("post", "/api/v1/workflows/runs"): "start_workflow_run",
    ("get", "/api/v1/workflows/runs/{request_id}"): "get_workflow_run",
    ("post", "/api/v1/acp/sessions"): "create_acp_session",
    ("get", "/api/v1/acp/sessions"): "list_acp_sessions",
    ("post", "/api/v1/acp/sessions/{session_id}/events"): "append_acp_session_event",
    ("get", "/api/v1/acp/sessions/{session_id}"): "get_acp_session",
    ("get", "/api/v1/acp/sessions/{session_id}/events"): "list_acp_session_events",
    ("post", "/api/v1/projects/{project_id}/inputs"): "add_input",
    ("get", "/api/v1/projects/{project_id}/inputs"): "list_inputs",
    ("post", "/api/v1/web/search"): "search_web",
    ("post", "/api/v1/web/fetch"): "fetch_web_page",
    ("post", "/api/v1/pairing/offers"): "create_pairing_offer",
    ("post", "/api/v1/pairing/claim"): "claim_pairing",
    ("get", "/api/v1/devices"): "list_devices",
    ("delete", "/api/v1/devices/{device_id}"): "revoke_device",
}
"""The names a generated client is built from. Changing one breaks that client."""


class Store:
    """The reads and writes `HubService` makes, over one project with one gate and one job."""

    def __init__(self, repo: Path) -> None:
        self.project = replace(_project(), repo_path=repo)
        self.gate = _gate(self.project)
        self.job = JobRecord(
            id=UUID("22222222-2222-4222-8222-222222222222"),
            project_id=self.project.project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            state=JobState.READY,
            priority=0,
            work_item_id="w1",
            payload={},
            requirement={},
            idempotency_key="k",
            attempts=0,
            max_attempts=3,
            run_after=AT,
            lease_owner=None,
            lease_expires_at=None,
            assigned_engine=None,
            last_error=None,
            created_at=AT,
            updated_at=AT,
        )
        self.event = LedgerEvent(
            event_id=UUID("44444444-4444-4444-8444-444444444444"),
            project_id=self.project.project_id,
            cycle=1,
            phase=Phase.BUILD,
            seq=1,
            kind=EventKind.PHASE_TRANSITIONED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=UUID("55555555-5555-4555-8555-555555555555"),
            provenance=Provenance.TRUSTED,
            produced_at=AT,
            payload={"to": "BUILD"},
            digest="d" * 64,
        )
        self.health = EngineHealthRecord(
            project_id=self.project.project_id,
            engine_id=EngineId.CLAUDELOOP,
            installed=True,
            version="1.0",
            conformance_ok=True,
            conformance_at=AT,
            auth_ok_at=AT,
            circuit=CircuitState.CLOSED,
            capacity_state=None,
            resets_at=None,
            probe_next_at=None,
            probe_attempt=0,
            consecutive_fail=0,
            ewma_failure=0.0,
            cost_usd_cycle=1.5,
            selected_count=2,
        )

    async def show(self, project_id: UUID) -> ProjectBudget:
        return ProjectBudget(
            project_id=project_id,
            name=self.project.name,
            cycle=1,
            budget=BudgetLedger(turns_spent=3, dollars_spent=1.5, max_turns=None, max_dollars=9.0),
            history=(CapHistoryEntry(AT, "host", "max_cycle_dollars", None, 9.0),),
        )

    async def queue(self, project_id: UUID) -> Sequence[QueueEntry]:
        return (QueueEntry(job=self.job, waiting_on=(self.job.id,)),)

    async def bump(
        self, project_id: UUID, job_id: UUID, *, source: str | None = None
    ) -> PriorityChange:
        return PriorityChange(
            action=PriorityAction.BUMP,
            requested_by=source or "host",
            target=job_id,
            moved=(MovedJob(job_id, 1, None),),
            swept=(MovedJob(job_id, None, 2),),
            kept=(job_id,),
            skipped=(job_id,),
        )

    async def search(self, project_id: UUID, query: Any) -> LedgerSearchResult:
        return LedgerSearchResult(events=(self.event,), truncated=False)

    async def range(self, project_id: UUID, *, from_seq: int, to_seq: int) -> Sequence[LedgerEvent]:
        return (self.event,)

    # What the dashboard reads for `status`.
    async def queue_depth(self, project_id: UUID) -> Mapping[JobState, int]:
        return {JobState.READY: 1}

    async def list_for_project(self, project_id: UUID) -> Sequence[EngineHealthRecord]:
        return (self.health,)

    async def all_for_project(self, project_id: UUID) -> Sequence[LedgerEvent]:
        return (self.event,)


@dataclass
class Resources:
    """What `CliHubProbes` reads."""

    projects: World
    jobs: Store
    engine_health_repo: Store
    ledger: Store
    clock: FakeClock


class Gates(Answers):
    async def answer(
        self,
        gate_id: UUID,
        answer: Mapping[str, object],
        *,
        by: str | None = None,
        request_id: str | None = None,
    ) -> GateAnswerOutcome:
        gate = next(g for g in self._world.gates if g.gate_id == gate_id)
        return GateAnswerOutcome(
            record=replace(
                gate,
                answer=answer,
                answered_by=by,
                answered_at=AT,
                answer_request_id=request_id,
            )
        )


class Commands:
    """`vibey <command> --json` for the lifecycle routes, in the shape each command prints."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, args: Sequence[str]) -> Any:
        from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult

        pid = str(self._store.project.project_id)
        if args[0] == "new":
            out = {"project_id": pid, "name": args[1], "outcome": "design job j"}
            return HubCommandResult(0, json.dumps(out), "")
        if args[0] == "abandon":
            report = AbandonPresenter().document(_Report(self._store), dry_run="--dry-run" in args)
            return HubCommandResult(0, json.dumps(report), "")
        return HubCommandResult(0, "done", "")


class _Report:
    """The fields of an abandonment report the presenter prints."""

    def __init__(self, store: Store) -> None:
        self.project = store.project
        self.left = Phase.BUILD
        self.already_abandoned = False
        self.written = True
        self.reason = "r"
        self.by = "host"
        self.account = "host"
        self.jobs = (store.job,)
        self.gates = (store.gate,)


class Folders:
    def make(self, folder: Path) -> None:
        folder.mkdir(parents=True)


class Workflows:
    async def start(self, argv: Sequence[str], *, request_id: str) -> RemoteCommand:
        return RemoteCommand(tuple(argv), request_id)

    async def poll(self, request_id: str) -> RemoteStatus:
        return RemoteStatus(request_id, RemoteState.DONE, exit_code=0, stdout="ok")


class PairingLedger:
    async def record(self, kind: EventKind, payload: Any, at: datetime) -> int:
        return 1


def _hub(tmp_path: Path) -> tuple[FastAPI, Store, HubPairing]:
    repo = tmp_path / "repo"
    repo.mkdir()
    store = Store(repo)
    world = World(projects=[store.project], gates=[store.gate])
    events = tmp_path / "lanes" / ".claudeloop" / "runs" / "r1" / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_text("line\n")
    os.utime(events, (AT.timestamp(), AT.timestamp()))
    state = tmp_path / "state"
    probes = CliHubProbes(
        resources=Resources(world, store, store, store, FakeClock(AT)),  # type: ignore[arg-type]
        settings=HubSettings(state_dir=state),
        store=LocalTokenStore(state),
        lanes=LaneScanner(
            engines=(LaneEngine("claudeloop", ".claudeloop"),),
            roots=(tmp_path / "lanes",),
            now=lambda: AT.timestamp() + 1,
        ),
    )
    service = HubService(
        projects=world,
        gates=world,  # type: ignore[arg-type]
        gate_lookup=Lookup(world),
        gate_answers=Gates(world),
        budgets=store,  # type: ignore[arg-type]
        queue=store,  # type: ignore[arg-type]
        ledger=store,
        ledger_range=store,
        documents=CliHubDocuments(),
        probes=probes,
        lifecycle=CliProjectLifecycle(
            projects_root=tmp_path / "made", runner=Commands(store), folders=Folders()
        ),
    )
    pairing = HubPairing(
        DeviceRegistry(state),
        PairingLedger(),
        clock=lambda: AT.timestamp(),
        fingerprint="ab" * 32,
        address=("127.0.0.1", 8765),
        digits=lambda: "123456",
    )

    async def ready() -> bool:
        return True

    app = HubAppFactory().build(
        service,
        authenticator=LocalTokenAuthenticator(TOKEN),
        allowed_hosts=HubBinding.hub_binding().allowed_hosts(8765, frozenset()),
        ready=ready,
        live=Quiet(),  # type: ignore[arg-type]
        pairing=pairing,
        workflows=Workflows(),  # type: ignore[arg-type]
        runs=RunOwnership(RUN_KEY),
        acp_sessions=AcpSessionService(Repository(), HubScopeSupport.hub_scopes()),
        web=WebToolsService(
            search=HubWebSearch(
                environ={}, opener=_opener(), notice=BackupNotice(write=lambda _: None)
            ),
            fetch=Fetch(),
            audit=Audit(),
            settings=WebToolSettings(),
            now=lambda: AT + timedelta(seconds=1),
            nonce=lambda: "n0nce",
        ),
        inputs=HubInputsService(FakeInputs()),
    )
    return app, store, pairing


def _requests(store: Store, tmp_path: Path, run_id: str) -> dict[tuple[str, str], Any]:
    """For each operation: the path, query and body to call it with, and the calls before it."""
    pid = str(store.project.project_id)
    gate = str(store.gate.gate_id)
    job = str(store.job.id)
    events = str(tmp_path / "lanes" / ".claudeloop" / "runs" / "r1" / "events.jsonl")
    session = {"session_id": SESSION, "cwd": "/w"}
    v1 = "/api/v1"
    made = [("post", f"{v1}/acp/sessions", {"json": session})]
    appended = [
        *made,
        (
            "post",
            f"{v1}/acp/sessions/{SESSION}/events",
            {"json": {"seq": 1, "kind": "mode", "payload": {"mode": "drive"}}},
        ),
    ]
    offered = [("post", f"{v1}/pairing/offers", {"json": {"scopes": ["view"]}})]
    claimed = [
        *offered,
        ("post", f"{v1}/pairing/claim", {"json": {"code": "123456", "name": "phone"}}),
    ]
    one = lambda **kw: kw  # noqa: E731 - a request's parts, named
    return {
        ("get", "/health/live"): one(),
        ("get", "/health/ready"): one(),
        ("get", "/api/metrics"): one(),
        ("get", f"{v1}/projects"): one(),
        ("post", f"{v1}/projects"): one(json={"name": "fresh", "intake": "x"}),
        ("get", f"{v1}/projects/{{project_id}}/status"): one(path={"project_id": pid}),
        ("get", f"{v1}/digest"): one(params={"project_id": pid}),
        ("get", f"{v1}/gates"): one(),
        ("post", f"{v1}/gates/{{gate_id}}/answer"): one(
            path={"gate_id": gate}, json={"answer": {"approved": True}, "request_id": "q"}
        ),
        ("get", f"{v1}/projects/{{project_id}}/budget"): one(path={"project_id": pid}),
        ("get", f"{v1}/projects/{{project_id}}/queue"): one(path={"project_id": pid}),
        ("post", f"{v1}/projects/{{project_id}}/queue/{{job_id}}/bump"): one(
            path={"project_id": pid, "job_id": job}
        ),
        ("post", f"{v1}/projects/{{project_id}}/work/start"): one(path={"project_id": pid}),
        ("post", f"{v1}/projects/{{project_id}}/build"): one(path={"project_id": pid}, json={}),
        ("post", f"{v1}/projects/{{project_id}}/work/pause"): one(path={"project_id": pid}),
        ("post", f"{v1}/projects/{{project_id}}/abandon"): one(
            path={"project_id": pid}, json={"reason": "r", "dry_run": True}
        ),
        ("get", f"{v1}/projects/{{project_id}}/ledger"): one(path={"project_id": pid}),
        ("get", f"{v1}/projects/{{project_id}}/ledger/after"): one(path={"project_id": pid}),
        ("get", f"{v1}/loops"): one(),
        ("get", f"{v1}/lanes"): one(),
        ("get", f"{v1}/lanes/tail"): one(params={"path": events}),
        ("get", f"{v1}/doctor"): one(),
        ("post", f"{v1}/chat/messages"): one(json={"message": "/gates", "project_id": pid}),
        ("post", f"{v1}/workflows/runs"): one(json={"argv": ["status"]}),
        ("get", f"{v1}/workflows/runs/{{request_id}}"): one(path={"request_id": run_id}),
        ("post", f"{v1}/acp/sessions"): one(json=session),
        ("get", f"{v1}/acp/sessions"): one(before=made),
        ("post", f"{v1}/acp/sessions/{{session_id}}/events"): one(
            path={"session_id": SESSION},
            json={"seq": 1, "kind": "mode", "payload": {"mode": "drive"}},
            before=made,
        ),
        ("get", f"{v1}/acp/sessions/{{session_id}}"): one(
            path={"session_id": SESSION}, before=appended
        ),
        ("get", f"{v1}/acp/sessions/{{session_id}}/events"): one(
            path={"session_id": SESSION}, before=appended
        ),
        ("post", f"{v1}/projects/{{project_id}}/inputs"): one(
            path={"project_id": pid}, json={"name": "n", "text": "t"}
        ),
        ("get", f"{v1}/projects/{{project_id}}/inputs"): one(
            path={"project_id": pid},
            before=[("post", f"{v1}/projects/{pid}/inputs", {"json": {"name": "n", "text": "t"}})],
        ),
        ("post", f"{v1}/web/search"): one(json={"query": "q"}),
        ("post", f"{v1}/web/fetch"): one(json={"url": "https://example.com/"}),
        ("post", f"{v1}/pairing/offers"): one(json={"scopes": ["view"]}),
        ("post", f"{v1}/pairing/claim"): one(
            json={"code": "123456", "name": "phone"}, before=offered
        ),
        ("get", f"{v1}/devices"): one(before=claimed),
        ("delete", f"{v1}/devices/{{device_id}}"): one(path={"device_id": "?"}, before=claimed),
    }


def _schema(node: Any) -> Any:
    """The committed schema with every `$ref` resolved against its components."""
    if isinstance(node, dict):
        if "$ref" in node:
            target: Any = DOCUMENT
            for part in node["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            return _schema(target)
        return {key: _schema(value) for key, value in node.items()}
    return [_schema(item) for item in node] if isinstance(node, list) else node


def _assert_declared(method: str, path: str, response: httpx.Response) -> None:
    responses = DOCUMENT["paths"][path][method]["responses"]
    assert str(response.status_code) in responses, (response.status_code, response.text)
    declared = responses[str(response.status_code)].get("content", {}).get("application/json")
    if declared is not None:
        Draft202012Validator(_schema(declared["schema"])).validate(response.json())


@pytest.mark.parametrize(("method", "path"), OPERATIONS)
def test_every_success_body_declares_a_shape(method: str, path: str) -> None:
    successes = {
        status: response
        for status, response in DOCUMENT["paths"][path][method]["responses"].items()
        if status.startswith("2")
    }
    assert successes
    for status, response in successes.items():
        schema = response.get("content", {}).get("application/json", {}).get("schema")
        assert schema, f"{method} {path} {status} declares no shape"


@pytest.mark.parametrize(("method", "path"), OPERATIONS)
async def test_every_operation_answers_as_the_contract_declares(
    method: str, path: str, tmp_path: Path
) -> None:
    app, store, _ = _hub(tmp_path)
    run_id = RunOwnership(RUN_KEY).mint("host", "a" * RunOwnership.NONCE_CHARS)
    request = _requests(store, tmp_path, run_id)[(method, path)]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=f"http://{HOST}"
    ) as client:
        parts = dict(request.get("path", {}))
        for verb, url, kwargs in request.get("before", []):
            done = await client.request(verb.upper(), url, headers=AUTH, **kwargs)
            assert done.is_success, (url, done.text)
            made = done.json()
            if "device_id" in parts and "device_id" in made:
                parts["device_id"] = made["device_id"]
        response = await client.request(
            method.upper(),
            path.format(**parts),
            headers=AUTH,
            params=request.get("params"),
            json=request.get("json"),
        )
    assert response.is_success, response.text
    _assert_declared(method, path, response)


GUARDED = [
    (method, path) for method, path in OPERATIONS if DOCUMENT["paths"][path][method].get("security")
]


@pytest.mark.parametrize(("method", "path"), GUARDED)
@pytest.mark.parametrize(
    ("headers", "status"),
    [({"host": HOST}, 401), ({**AUTH, "host": "evil.example"}, 421)],
    ids=["no token", "wrong host"],
)
async def test_a_refused_caller_gets_a_declared_status(
    method: str, path: str, headers: dict[str, str], status: int, tmp_path: Path
) -> None:
    app, store, _ = _hub(tmp_path)
    url = path.format(
        project_id=store.project.project_id,
        gate_id=store.gate.gate_id,
        job_id=store.job.id,
        session_id=SESSION,
        request_id="x",
        device_id="d",
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=f"http://{HOST}"
    ) as client:
        response = await client.request(method.upper(), url, headers=headers)
    assert response.status_code == status
    _assert_declared(method, path, response)


@pytest.mark.parametrize(("method", "path"), [(m, p) for m, p in OPERATIONS if "{project_id}" in p])
async def test_a_malformed_id_is_refused_with_a_declared_status(
    method: str, path: str, tmp_path: Path
) -> None:
    app, store, _ = _hub(tmp_path)
    url = path.format(project_id="nope", job_id="nope")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=f"http://{HOST}"
    ) as client:
        response = await client.request(method.upper(), url, headers=AUTH, json={})
    assert response.status_code == 422
    _assert_declared(method, path, response)


def test_the_app_registers_exactly_the_documented_operations(tmp_path: Path) -> None:
    app, _, _ = _hub(tmp_path)
    registered = {
        (method.lower(), route.path)
        for route in app.routes
        if isinstance(route, APIRoute) and route.include_in_schema
        for method in route.methods
    }
    assert registered == set(OPERATIONS)
    assert set(OPERATIONS) == set(_requests(Store(tmp_path), tmp_path, "r"))


def test_every_operation_keeps_its_stable_id() -> None:
    declared = {(m, p): DOCUMENT["paths"][p][m]["operationId"] for m, p in OPERATIONS}
    assert declared == OPERATION_IDS
    assert len(set(declared.values())) == len(declared)


def test_every_success_body_is_a_named_component() -> None:
    components = DOCUMENT["components"]["schemas"]
    for name, schema in HubResponseSchemas.NAMED.items():
        assert components[name] == schema, name
    used = set()
    for method, path in OPERATIONS:
        for status, response in DOCUMENT["paths"][path][method]["responses"].items():
            if status.startswith("2"):
                schema = response["content"]["application/json"]["schema"]
                assert set(schema) == {"$ref"}, (method, path, schema)
                used.add(schema["$ref"].removeprefix("#/components/schemas/"))
    assert used == set(HubResponseSchemas.NAMED)


def test_naming_a_response_never_hides_a_request_body(tmp_path: Path) -> None:
    app, _, _ = _hub(tmp_path)
    requests = {
        ref["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
        for path in app.openapi()["paths"].values()
        for operation in path.values()
        if (ref := operation.get("requestBody"))
    }
    assert requests and not requests & set(HubResponseSchemas.NAMED)
    # Asked for twice, the document is the same one.
    assert app.openapi() == app.openapi()
