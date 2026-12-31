# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's HTTP surface: every route, and the hardening in front of all of them.

The service behind the app is a fake that returns which use case ran, so these tests
are about the surface alone: who may reach a route (Host allowlist, principal), what
every response carries (security headers, never a CORS header), and how each refusal
the service raises reads over HTTP. The use cases themselves are tested in
tests/application/test_hub_service.py, and end to end in tests/cli/test_serve_cli.py.
"""

import asyncio
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.invalid_actor_label import InvalidActorLabel
from vibey.domain.engine.models.invalid_answer import InvalidAnswer
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.lifecycle_conflict import LifecycleConflict
from vibey.domain.engine.models.lifecycle_failed import LifecycleFailed
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.domain.engine.models.priority_refused import PriorityRefused
from vibey.domain.engine.models.reorder_refused import ReorderRefused
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.hub_binding import HubBinding
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.run_ownership import RunOwnership
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.engine_app import EngineApp
from vibey.infrastructure.engine.controllers.first_of import FirstOf
from vibey.infrastructure.engine.controllers.hub_app_factory import HubAppFactory
from vibey.infrastructure.engine.controllers.local_token_authenticator import (
    LocalTokenAuthenticator,
)
from vibey.infrastructure.engine.services.interfaces.hub_app_factory_interface import (
    HubAppFactoryInterface,
)

TOKEN = "t0ken"
HOST = "127.0.0.1:8765"
AUTH = {"authorization": f"Bearer {TOKEN}", "host": HOST}
PID = UUID("11111111-1111-4111-8111-111111111111")
JOB = UUID("22222222-2222-4222-8222-222222222222")
GATE = UUID("33333333-3333-4333-8333-333333333333")


class Service:
    """Returns the name of the use case that ran, and what it was given."""

    def __init__(self) -> None:
        self.raises: Exception | None = None

    def _done(self, name: str, *args: Any) -> Any:
        if self.raises is not None:
            raise self.raises
        return {"ran": name, "args": [str(arg) for arg in args]}

    async def projects(self, principal: HubPrincipal) -> Any:
        return self._done("projects", principal.name)

    async def status(self, principal: HubPrincipal, project_id: UUID) -> Any:
        return self._done("status", project_id)

    async def digest(self, principal: HubPrincipal, project_id: UUID | None) -> Any:
        return self._done("digest", project_id)

    async def gates(self, principal: HubPrincipal, project_id: UUID | None) -> Any:
        return self._done("gates", project_id)

    async def answer_gate(
        self, principal: HubPrincipal, gate_id: UUID, answer: Any, *, request_id: str | None
    ) -> Any:
        return self._done("answer_gate", gate_id, answer, request_id)

    async def budget(self, principal: HubPrincipal, project_id: UUID) -> Any:
        return self._done("budget", project_id)

    async def queue(self, principal: HubPrincipal, project_id: UUID) -> Any:
        return self._done("queue", project_id)

    async def bump(self, principal: HubPrincipal, project_id: UUID, job_id: UUID) -> Any:
        return self._done("bump", project_id, job_id)

    async def create_project(
        self,
        principal: HubPrincipal,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        no_deploy: bool = False,
    ) -> Any:
        return self._done("create_project", name, intake, *(["no_deploy"] if no_deploy else []))

    async def skip_design(
        self,
        principal: HubPrincipal,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
    ) -> Any:
        return self._done("skip_design", project_id, list(checks), plan)

    async def start_work(self, principal: HubPrincipal, project_id: UUID) -> Any:
        return self._done("start_work", project_id)

    async def pause_work(self, principal: HubPrincipal, project_id: UUID) -> Any:
        return self._done("pause_work", project_id)

    async def abandon_project(
        self, principal: HubPrincipal, project_id: UUID, reason: str, *, dry_run: bool
    ) -> Any:
        return self._done("abandon_project", project_id, reason, dry_run)

    async def ledger(
        self,
        principal: HubPrincipal,
        project_id: UUID,
        *,
        text: str | None,
        kinds: Any,
        actor: str | None,
        limit: int,
    ) -> Any:
        return self._done("ledger", project_id, text, list(kinds), actor, limit)

    def loops(self, principal: HubPrincipal) -> Any:
        return self._done("loops")

    def lanes(self, principal: HubPrincipal) -> Any:
        return self._done("lanes")

    async def doctor(self, principal: HubPrincipal) -> Any:
        return self._done("doctor")

    async def ledger_after(
        self, principal: HubPrincipal, project_id: UUID, *, after: int, limit: int
    ) -> Any:
        return self._done("ledger_after", project_id, after, limit)

    def lane_tail(self, principal: HubPrincipal, events_path: str, after: int) -> Any:
        return self._done("lane_tail", events_path, after)

    async def chat(
        self,
        principal: HubPrincipal,
        message: str,
        *,
        project_id: UUID | None = None,
        request_id: str | None = None,
    ) -> Any:
        return self._done("chat", message, project_id, request_id)


class Quiet:
    """A live feed nobody announces on."""

    def __init__(self) -> None:
        self.subscribed: list[UUID] = []

    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    @contextmanager
    def subscribe(self, project_id: UUID) -> Iterator[asyncio.Queue[int]]:
        self.subscribed.append(project_id)
        yield asyncio.Queue(maxsize=1)


class Nobody:
    """Names a principal with no scopes for any request."""

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        return HubPrincipal(name="nobody")


def _app(
    service: Service | None = None,
    *,
    ready: bool = True,
    authenticator: Any = None,
    factory: HubAppFactory | None = None,
) -> FastAPI:
    async def readiness() -> bool:
        return ready

    return (factory or HubAppFactory()).build(
        service or Service(),  # type: ignore[arg-type]
        authenticator=authenticator or LocalTokenAuthenticator(TOKEN),
        allowed_hosts=HubBinding.hub_binding().allowed_hosts(8765, frozenset()),
        ready=readiness,
        live=Quiet(),
    )


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=f"http://{HOST}")


def test_the_factory_meets_its_declared_seam() -> None:
    assert isinstance(HubAppFactory(), HubAppFactoryInterface)


@pytest.mark.parametrize(
    ("method", "path", "ran", "body"),
    [
        ("GET", "/api/v1/projects", "projects", None),
        ("GET", f"/api/v1/projects/{PID}/status", "status", None),
        ("GET", "/api/v1/digest", "digest", None),
        ("GET", f"/api/v1/digest?project_id={PID}", "digest", None),
        ("GET", "/api/v1/gates", "gates", None),
        ("GET", f"/api/v1/gates?project_id={PID}", "gates", None),
        ("POST", f"/api/v1/gates/{GATE}/answer", "answer_gate", {"answer": {"verdict": "ok"}}),
        ("GET", f"/api/v1/projects/{PID}/budget", "budget", None),
        ("GET", f"/api/v1/projects/{PID}/queue", "queue", None),
        ("POST", f"/api/v1/projects/{PID}/queue/{JOB}/bump", "bump", None),
        ("POST", f"/api/v1/projects/{PID}/work/start", "start_work", None),
        ("POST", f"/api/v1/projects/{PID}/work/pause", "pause_work", None),
        (
            "POST",
            f"/api/v1/projects/{PID}/abandon",
            "abandon_project",
            {"reason": "not needed", "dry_run": True},
        ),
        ("GET", f"/api/v1/projects/{PID}/ledger?text=x&kind=GateAnswered&limit=3", "ledger", None),
        ("GET", "/api/v1/loops", "loops", None),
        ("GET", "/api/v1/lanes", "lanes", None),
        ("GET", "/api/v1/doctor", "doctor", None),
        ("GET", f"/api/v1/projects/{PID}/ledger/after?seq=4&limit=9", "ledger_after", None),
        ("GET", "/api/v1/lanes/tail?path=/x/events.jsonl&after=3", "lane_tail", None),
        (
            "POST",
            "/api/v1/chat/messages",
            "chat",
            {"message": "/status", "project_id": str(PID), "request_id": "req-1"},
        ),
    ],
)
async def test_every_route_runs_its_use_case_for_the_host(
    method: str, path: str, ran: str, body: Any
) -> None:
    async with _client(_app()) as client:
        response = await client.request(method, path, headers=AUTH, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["ran"] == ran
    for name, value in EngineApp.SECURITY_HEADERS.items():
        assert response.headers[name] == value


async def test_the_ledger_route_passes_every_filter_through() -> None:
    async with _client(_app()) as client:
        response = await client.get(
            f"/api/v1/projects/{PID}/ledger?text=x&kind=A&kind=B&actor=me&limit=3", headers=AUTH
        )
    assert response.json()["args"] == [str(PID), "x", "['A', 'B']", "me", "3"]


async def test_a_request_that_proves_nothing_is_refused_before_any_route() -> None:
    service = Service()
    service.raises = AssertionError("no route may run")
    async with _client(_app(service)) as client:
        missing = await client.get("/api/v1/projects", headers={"host": HOST})
        wrong = await client.get(
            "/api/v1/projects", headers={"host": HOST, "authorization": "Bearer nope"}
        )
        basic = await client.get(
            "/api/v1/projects", headers={"host": HOST, "authorization": f"Basic {TOKEN}"}
        )
    assert [missing.status_code, wrong.status_code, basic.status_code] == [401, 401, 401]


@pytest.mark.parametrize(
    "host", ["attacker.example:8765", "attacker.example", "192.168.1.20:8765", ""]
)
async def test_dns_rebinding_a_host_it_does_not_expect_is_refused(host: str) -> None:
    service = Service()
    service.raises = AssertionError("no route may run")
    async with _client(_app(service)) as client:
        response = await client.get("/api/v1/projects", headers={**AUTH, "host": host})
        probe = await client.get("/health/live", headers={"host": host})
    assert response.status_code == 421 and probe.status_code == 421
    assert response.headers["content-security-policy"].startswith("default-src 'none'")


async def test_no_cross_origin_reader_is_ever_admitted() -> None:
    async with _client(_app()) as client:
        simple = await client.get(
            "/api/v1/projects", headers={**AUTH, "origin": "https://attacker.example"}
        )
        preflight = await client.options(
            "/api/v1/projects",
            headers={
                "host": HOST,
                "origin": "https://attacker.example",
                "access-control-request-method": "GET",
            },
        )
    for response in (simple, preflight):
        assert not [name for name in response.headers if name.startswith("access-control-")]
    assert preflight.status_code == 405


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (HubForbidden("no"), 403),
        (UnknownProject("no"), 404),
        (UnknownGate("no"), 404),
        (GateAlreadyAnswered("g", answered_by="x", answered_at="t"), 409),
        (PriorityRefused("hub", "no grant"), 403),
        (ReorderRefused("no"), 409),
        (InvalidAnswer("no"), 422),
        (InvalidActorLabel("no"), 422),
        (InvalidLedgerQuery("no"), 422),
        (LifecycleInvalid("no"), 422),
        (LifecycleConflict("no"), 409),
        (LifecycleUnavailable("no"), 503),
        (LifecycleFailed("no"), 502),
    ],
)
async def test_each_refusal_reads_as_its_status(error: Exception, status: int) -> None:
    service = Service()
    service.raises = error
    async with _client(_app(service)) as client:
        response = await client.get("/api/v1/projects", headers=AUTH)
    assert response.status_code == status
    assert response.json() == {"detail": str(error)}


async def test_starting_a_project_is_a_201_that_passes_the_name_and_intake_on() -> None:
    async with _client(_app()) as client:
        response = await client.post(
            "/api/v1/projects", headers=AUTH, json={"name": "greeter", "intake": "a page"}
        )
    assert response.status_code == 201
    assert response.json() == {"ran": "create_project", "args": ["greeter", "a page"]}


async def test_no_deploy_in_the_body_is_passed_on() -> None:
    async with _client(_app()) as client:
        response = await client.post(
            "/api/v1/projects", headers=AUTH, json={"name": "greeter", "no_deploy": True}
        )
    assert response.json()["args"] == ["greeter", "", "no_deploy"]


async def test_the_intake_is_optional_and_a_path_or_extra_key_is_refused() -> None:
    async with _client(_app()) as client:
        bare = await client.post("/api/v1/projects", headers=AUTH, json={"name": "greeter"})
        with_path = await client.post(
            "/api/v1/projects", headers=AUTH, json={"name": "greeter", "repo": "/etc"}
        )
        unwind = await client.post(
            f"/api/v1/projects/{PID}/abandon", headers=AUTH, json={"reason": "r", "force": True}
        )
    assert bare.status_code == 201 and bare.json()["args"] == ["greeter", ""]
    # A device names no folder: an unknown key is a 422, never a path the host would use.
    assert with_path.status_code == 422 and unwind.status_code == 422


async def test_an_answer_body_with_unknown_keys_is_refused() -> None:
    async with _client(_app()) as client:
        response = await client.post(
            f"/api/v1/gates/{GATE}/answer",
            headers=AUTH,
            json={"answer": {}, "scopes": ["spend"]},
        )
    assert response.status_code == 422


async def test_the_probes_need_no_principal_and_say_only_live_or_ready() -> None:
    async with _client(_app(ready=True)) as client:
        live = await client.get("/health/live", headers={"host": HOST})
        ready = await client.get("/health/ready", headers={"host": HOST})
    async with _client(_app(ready=False)) as client:
        not_ready = await client.get("/health/ready", headers={"host": HOST})
    assert live.json() == {"status": "live"}
    assert ready.json() == {"status": "ready"}
    assert not_ready.status_code == 503 and not_ready.json() == {"status": "not ready"}


async def test_metrics_need_view() -> None:
    async with _client(_app()) as client:
        host = await client.get("/api/metrics", headers=AUTH)
    async with _client(_app(authenticator=Nobody())) as client:
        nobody = await client.get("/api/metrics", headers={"host": HOST})
    assert host.status_code == 200 and "alert_counters" in host.json()
    assert nobody.status_code == 403


async def test_the_rate_limit_answers_429_with_an_empty_body() -> None:
    factory = HubAppFactory(requests_per_second=0.0, burst=1.0)
    async with _client(_app(factory=factory)) as client:
        first = await client.get("/api/v1/projects", headers=AUTH)
        second = await client.get("/api/v1/projects", headers=AUTH)
    assert first.status_code == 200 and second.status_code == 429


async def test_the_openapi_document_is_version_one_and_3_1() -> None:
    async with _client(_app()) as client:
        document = (
            await client.get(
                f"/api/v{EngineApp.HUB_API_VERSION}/openapi.json", headers={"host": HOST}
            )
        ).json()
    assert document["openapi"] == "3.1.0"
    assert document["info"]["version"] == "1"
    assert all(
        path.startswith(("/api/v1/", "/health/", "/api/metrics")) for path in document["paths"]
    )


async def test_first_of_asks_each_authenticator_in_turn() -> None:
    request = HubRequest(method="GET", path="/", query="", headers={}, body=b"")
    assert await FirstOf([LocalTokenAuthenticator(TOKEN), Nobody()]).authenticate(request) == (
        HubPrincipal(name="nobody")
    )
    assert await FirstOf([LocalTokenAuthenticator(TOKEN)]).authenticate(request) is None


async def test_an_oversized_or_unmeasured_body_is_refused_before_it_is_read() -> None:
    service = Service()
    service.raises = AssertionError("no route may run")
    async with _client(_app(service)) as client:
        big = await client.post(
            f"/api/v1/gates/{GATE}/answer", headers=AUTH, content=b"x" * (64 * 1024 + 1)
        )
        bogus = await client.post(
            f"/api/v1/gates/{GATE}/answer", headers={**AUTH, "content-length": "lots"}, content=b""
        )

        async def stream() -> Any:
            yield b"{}"

        chunked = await client.post(f"/api/v1/gates/{GATE}/answer", headers=AUTH, content=stream())
    assert [big.status_code, bogus.status_code, chunked.status_code] == [413, 413, 411]


async def test_a_flood_of_failed_attempts_never_starves_the_host() -> None:
    factory = HubAppFactory(requests_per_second=0.0, burst=5.0)
    async with _client(_app(factory=factory)) as client:
        failed = [
            (await client.get("/api/v1/projects", headers={"host": HOST})).status_code
            for _ in range(12)
        ]
        host = await client.get("/api/v1/projects", headers=AUTH)
    assert failed[:10] == [401] * 10 and failed[10:] == [429, 429]
    assert host.status_code == 200


def test_no_route_offers_what_the_hub_never_offers() -> None:
    """NEVER_FROM_THE_HUB is enforced by the routes that exist: none touches a reserved
    capability, and the only route under a budget is a read (security review of #1155)."""
    words = {
        "declare_paid_use": ("paid", "declare"),
        "no_cap": ("nocap", "no-cap", "no_cap"),
        "change_caps": ("caps", "cap"),
        "database_dsn": ("dsn", "database"),
        "migrations": ("migrat",),
        "canon": ("canon", "doctrine"),
        "state_sync": ("state",),
    }
    assert set(words) == HubScopeSupport.NEVER_FROM_THE_HUB
    app = _app()
    for route in app.routes:
        path = getattr(route, "path", "")
        segments = [part for part in path.lower().split("/") if part]
        for capability, fragments in words.items():
            assert HubScopeSupport.hub_scopes().reserved(capability)
            assert not any(f in segment for f in fragments for segment in segments), (
                path,
                capability,
            )
        if "budget" in path:
            assert getattr(route, "methods", set()) == {"GET"}


# --------------------------------------------------------------------------- workflows


RUN_KEY = bytes(range(32))
CLI_ID = "0123456789abcdef"
"""A request id `vibey -w` makes on the host: random, minted for no principal."""


class Remote:
    """A workflows service that records what it was asked."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.started: list[tuple[str, ...]] = []
        self.ids: list[str] = []
        self.polled: list[str] = []

    async def start(self, argv: Any, *, request_id: str | None = None) -> Any:
        from vibey.domain.engine.services.remote_command import RemoteCommand

        if self.error is not None:
            raise self.error
        self.started.append(tuple(argv))
        command = RemoteCommand(tuple(argv), request_id or CLI_ID)
        self.ids.append(command.request_id)
        return command

    async def poll(self, request_id: str) -> Any:
        from vibey.domain.engine.models.remote_state import RemoteState
        from vibey.domain.engine.services.remote_status import RemoteStatus

        self.polled.append(request_id)
        return RemoteStatus(request_id, RemoteState.DONE, url="u", exit_code=0, stdout="ok\n")

    async def run(self, argv: Any) -> Any:  # pragma: no cover - the hub never waits
        raise AssertionError


class Device:
    """Names a paired device holding exactly `scopes`."""

    def __init__(self, *scopes: str, name: str = "device:phone") -> None:
        self.scopes = HubScopeSupport.hub_scopes().parse(frozenset(scopes))
        self.name = name

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        return HubPrincipal(name=self.name, scopes=self.scopes)


class Either:
    """The host with the token, else whichever device the `x-as` header names."""

    def __init__(self, *devices: Device) -> None:
        self.host = LocalTokenAuthenticator(TOKEN)
        self.devices = {device.name: device for device in devices}

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        host = await self.host.authenticate(request)
        if host is not None:
            return host
        return await self.devices[request.headers["x-as"]].authenticate(request)


def _workflows_app(
    remote: Remote | None, authenticator: Any = None, *, runs: bool = True
) -> FastAPI:
    async def readiness() -> bool:
        return True

    return HubAppFactory().build(
        Service(),  # type: ignore[arg-type]
        authenticator=authenticator or LocalTokenAuthenticator(TOKEN),
        allowed_hosts=HubBinding.hub_binding().allowed_hosts(8765, frozenset()),
        ready=readiness,
        live=Quiet(),
        workflows=remote,  # type: ignore[arg-type]
        runs=RunOwnership(RUN_KEY) if runs else None,
    )


AUTH = {"Authorization": f"Bearer {TOKEN}"}


async def test_the_host_sends_a_command_to_the_workflows_and_reads_it_back() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote)) as client:
        started = await client.post(
            "/api/v1/workflows/runs", json={"argv": ["status", "--json"]}, headers=AUTH
        )
        assert started.status_code == 202
        request_id = started.json()["request_id"]
        assert started.json()["state"] == "queued"
        assert RunOwnership(RUN_KEY).owns("host", request_id) and remote.ids == [request_id]
        polled = await client.get(f"/api/v1/workflows/runs/{request_id}", headers=AUTH)
        # The host reads any run, one its own CLI started with a random id included.
        cli = await client.get(f"/api/v1/workflows/runs/{CLI_ID}", headers=AUTH)
    assert polled.status_code == 200 and polled.json()["stdout"] == "ok\n"
    assert cli.status_code == 200
    assert remote.started == [("status", "--json")] and remote.polled == [request_id, CLI_ID]


async def test_a_device_needs_the_workflows_scope() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Device("view", "run"))) as client:
        refused = await client.post("/api/v1/workflows/runs", json={"argv": ["doctor"]})
        read = await client.get("/api/v1/workflows/runs/0123456789abcdef")
    assert refused.status_code == 403 and read.status_code == 403
    assert remote.started == [] and remote.polled == []
    async with _client(_workflows_app(remote, Device("workflows", "view"))) as client:
        allowed = await client.post("/api/v1/workflows/runs", json={"argv": ["doctor"]})
    assert allowed.status_code == 202


@pytest.mark.parametrize(
    ("scopes", "argv", "needs"),
    [
        (("workflows",), ["status"], "view"),
        (("workflows", "view", "answer"), ["answer", "g"], "spend"),
        (("workflows", "view"), ["queue", "bump", "j"], "bump"),
        (("workflows", "view", "run", "bump", "answer", "spend"), ["new", "x"], "acp_sessions"),
        (
            ("workflows", "view", "run", "bump", "answer", "spend", "acp_sessions"),
            ["new", "x"],
            "web",
        ),
        (
            ("workflows", "view", "run", "bump", "answer", "spend", "acp_sessions", "web"),
            ["new", "x"],
            "",
        ),
    ],
)
async def test_workflows_alone_never_lets_a_device_do_what_its_other_scopes_do_not(
    scopes: tuple[str, ...], argv: list[str], needs: str
) -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Device(*scopes))) as client:
        refused = await client.post("/api/v1/workflows/runs", json={"argv": argv})
    if needs:
        assert refused.status_code == 403 and needs in refused.json()["detail"]
        assert remote.started == []
    else:  # every scope the hub defines is held: an unclassified command may run
        assert refused.status_code == 202


@pytest.mark.parametrize(
    "argv",
    [
        ["migrate"],
        ["budget", "no-cap"],
        ["-v", "budget", "set", "p", "--usd", "5"],
        ["budget", "cap"],
        ["state", "sync"],
    ],
)
async def test_a_command_reaching_what_the_hub_never_offers_is_refused(argv: list[str]) -> None:
    remote = Remote()
    async with _client(_workflows_app(remote)) as client:
        refused = await client.post("/api/v1/workflows/runs", json={"argv": argv}, headers=AUTH)
    assert refused.status_code == 403 and "which the hub never offers" in refused.json()["detail"]
    assert remote.started == []


@pytest.mark.parametrize("runs", [True, False])
async def test_without_a_workflows_service_or_its_run_key_the_routes_say_503(runs: bool) -> None:
    remote = None if runs else Remote()
    async with _client(_workflows_app(remote, runs=runs)) as client:
        posted = await client.post(
            "/api/v1/workflows/runs", json={"argv": ["doctor"]}, headers=AUTH
        )
        polled = await client.get(f"/api/v1/workflows/runs/{CLI_ID}", headers=AUTH)
    assert posted.status_code == 503 and "not enabled" in posted.json()["detail"]
    assert polled.status_code == 503
    assert remote is None or (remote.started == [] and remote.polled == [])


PHONE = Device("workflows", "view", name="device:phone")
TABLET = Device("workflows", "view", name="device:tablet")


async def _started_by(client: httpx.AsyncClient, who: str) -> str:
    started = await client.post(
        "/api/v1/workflows/runs", json={"argv": ["status"]}, headers={"x-as": who}
    )
    assert started.status_code == 202, started.text
    return str(started.json()["request_id"])


async def test_a_device_reads_back_the_run_it_started() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE))) as client:
        request_id = await _started_by(client, PHONE.name)
        polled = await client.get(
            f"/api/v1/workflows/runs/{request_id}", headers={"x-as": PHONE.name}
        )
    assert polled.status_code == 200 and polled.json()["stdout"] == "ok\n"
    assert remote.polled == [request_id]
    assert RunOwnership(RUN_KEY).owns(PHONE.name, request_id)


async def test_another_device_cannot_read_a_run_it_did_not_start() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE, TABLET))) as client:
        request_id = await _started_by(client, PHONE.name)
        stolen = await client.get(
            f"/api/v1/workflows/runs/{request_id}", headers={"x-as": TABLET.name}
        )
        # Told exactly what it is told of a run that was never started.
        unknown = await client.get(
            f"/api/v1/workflows/runs/{'f' * 24}-{'0' * 32}", headers={"x-as": TABLET.name}
        )
    assert stolen.status_code == unknown.status_code == 404
    assert stolen.json() == unknown.json() == {"detail": EngineApp.UNKNOWN_RUN}
    for name, value in EngineApp.SECURITY_HEADERS.items():
        assert stolen.headers[name] == value
    assert remote.polled == []


async def test_a_device_cannot_read_a_run_the_host_started() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE))) as client:
        hosted = await client.post(
            "/api/v1/workflows/runs", json={"argv": ["status"]}, headers=AUTH
        )
        host_id = hosted.json()["request_id"]
        minted = await client.get(f"/api/v1/workflows/runs/{host_id}", headers={"x-as": PHONE.name})
        cli = await client.get(f"/api/v1/workflows/runs/{CLI_ID}", headers={"x-as": PHONE.name})
    assert minted.status_code == cli.status_code == 404
    assert remote.polled == []


async def test_the_host_reads_a_run_a_device_started() -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE))) as client:
        request_id = await _started_by(client, PHONE.name)
        polled = await client.get(f"/api/v1/workflows/runs/{request_id}", headers=AUTH)
    assert polled.status_code == 200 and remote.polled == [request_id]


@pytest.mark.parametrize("index", [0, 23, 25, 56])
async def test_a_tampered_request_id_is_refused(index: int) -> None:
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE))) as client:
        request_id = await _started_by(client, PHONE.name)
        flipped = "1" if request_id[index] == "0" else "0"
        tampered = request_id[:index] + flipped + request_id[index + 1 :]
        polled = await client.get(
            f"/api/v1/workflows/runs/{tampered}", headers={"x-as": PHONE.name}
        )
    assert polled.status_code == 404 and polled.json() == {"detail": EngineApp.UNKNOWN_RUN}
    assert remote.polled == []


async def test_a_restarted_hub_with_the_same_key_still_knows_whose_run_it_is() -> None:
    async with _client(_workflows_app(Remote(), Either(PHONE))) as client:
        request_id = await _started_by(client, PHONE.name)
    remote = Remote()
    async with _client(_workflows_app(remote, Either(PHONE, TABLET))) as client:
        mine = await client.get(
            f"/api/v1/workflows/runs/{request_id}", headers={"x-as": PHONE.name}
        )
        theirs = await client.get(
            f"/api/v1/workflows/runs/{request_id}", headers={"x-as": TABLET.name}
        )
    assert mine.status_code == 200 and theirs.status_code == 404
    assert remote.polled == [request_id]


async def test_an_empty_command_line_is_refused_before_the_service() -> None:
    async with _client(_workflows_app(Remote())) as client:
        empty = await client.post("/api/v1/workflows/runs", json={"argv": []}, headers=AUTH)
    assert empty.status_code == 422


@pytest.mark.parametrize(
    ("error", "status"),
    [
        ("refused", 422),
        ("github", 502),
    ],
)
async def test_a_refused_command_or_a_github_failure_reads_as_its_status(
    error: str, status: int
) -> None:
    from vibey.domain.engine.models.remote_command_refused import RemoteCommandRefused
    from vibey.infrastructure.engine.models.gh_workflows_error import GhWorkflowsError

    raised = (
        RemoteCommandRefused("cannot itself carry -w")
        if error == "refused"
        else GhWorkflowsError("HTTP 403")
    )
    async with _client(_workflows_app(Remote(raised))) as client:
        answered = await client.post(
            "/api/v1/workflows/runs", json={"argv": ["doctor"]}, headers=AUTH
        )
    assert answered.status_code == status and answered.json()["detail"] == str(raised)
