# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey serve`, end to end against real Postgres, and its contract with the CLI.

The server is replaced by one that, instead of listening, drives the built app in-process
(httpx over ASGI) and records every response -- so each test exercises exactly what
`vibey serve` composes: the settings, the binding, the token, the services, the
presenters and the hardened app. The contract tests hold the hub's documents equal to
what the matching `vibey ... --json` prints for the same database: one contract, two
readers (doctrine 7). `docs/reference/hub-api.json` is held equal to `--openapi`.
"""

import asyncio
import json
import os
import socket
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest
import typer
from fastapi import FastAPI
from typer.testing import CliRunner

from tests.db_roles import TestDatabaseRoles
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.session_token_lookup import SessionTokenLookup
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_hub_probes import CliHubProbes
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.serve_command_interface import ServeCommandInterface
from vibey.cli.engine.services.serve import Serve
from vibey.cli.engine.services.serve_command import ServeCommand
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.session_principal import SessionPrincipal
from vibey.infrastructure.engine.controllers.lane_scanner import LaneScanner
from vibey.infrastructure.engine.controllers.mdns_advertiser import MdnsAdvertiser
from vibey.infrastructure.engine.controllers.serve_lock import ServeLock
from vibey.infrastructure.engine.controllers.session_registry import SessionRegistry
from vibey.infrastructure.engine.controllers.uvicorn_server import UvicornServer
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.schema_not_migrated import SchemaNotMigrated
from vibey.infrastructure.engine.models.serving_record import ServingRecord
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
REPO_ROOT = Path(__file__).resolve().parents[2]
COMMITTED = REPO_ROOT / "docs" / "reference" / "hub-api.json"

type Drive = Callable[[httpx.AsyncClient, str], Awaitable[None]]


class Bound:
    """What `Driven.bind` hands back: the address as it was asked for; nothing listens."""

    def __init__(self, host: str, port: int) -> None:
        self.address = (host, port)
        self.closed = False

    def getsockname(self) -> tuple[str, int]:
        return self.address

    def close(self) -> None:
        self.closed = True

    def dup(self) -> "Bound":
        return Bound(*self.address)


class Driven:
    """A server that serves nothing: it hands the built app to `drive`, then returns."""

    def __init__(self, drive: Drive) -> None:
        self._drive = drive
        self.state: Path | None = None
        self.bound: tuple[str, int] | None = None
        self.app: FastAPI | None = None
        self.sockets: list[Any] = []

    def bind(self, host: str, port: int) -> list[Any]:
        self.sockets.append(Bound(host, port))
        return [self.sockets[-1]]

    async def serve(self, app: FastAPI, *, sockets: Any, tls: Any = None) -> None:
        host, port = sockets[0].getsockname()[:2]
        self.bound, self.app, self.tls = (host, port), app, tls
        shown = f"[{host}]" if ":" in host else host
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url=f"http://{shown}:{port}"
        ) as client:
            assert self.state is not None
            token = (self.state / "token").read_text().strip()
            await self._drive(client, token)


class Names:
    def names(self, bound: str) -> frozenset[str]:
        return frozenset({"studio.local", bound})


class Advertiser:
    """Records advertisements instead of announcing anything on this computer's network."""

    def __init__(self) -> None:
        self.adverts: list[dict[str, Any]] = []
        self.closed = 0

    async def advertise(self, **fields: Any) -> "Advertiser":
        self.adverts.append(fields)
        return self

    async def close(self) -> None:
        self.closed += 1

    @staticmethod
    def lan_addresses(names: frozenset[str]) -> list[str]:
        return MdnsAdvertiser.lan_addresses(names)

    @staticmethod
    def instance() -> str:
        return "studio"


def _command(
    tmp_path: Path, server: Driven, toml: str = "", advertiser: Advertiser | None = None
) -> ServeCommand:
    state = tmp_path / "state"
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{state}'\n{toml}")
    server.state = state
    return ServeCommand(
        server=server,
        names=Names(),
        config_path=lambda: tmp_path / "vibey.toml",
        advertiser=advertiser or Advertiser(),
    )


# -- no database --------------------------------------------------------------------------


def test_the_command_meets_its_declared_seam() -> None:
    assert isinstance(Serve.serve_instance(), ServeCommandInterface)


def test_the_cli_imports_without_the_hub_extra() -> None:
    """FastAPI and uvicorn ship only in the `hub` extra; the container image installs no
    extras, so every other command must run without them (its `--version` contract did not)."""
    import subprocess
    import sys

    probe = (
        "import sys\n"
        "sys.modules['fastapi'] = None\n"
        "sys.modules['uvicorn'] = None\n"
        "import vibey.cli.engine.controllers.main\n"
        "assert 'vibey.infrastructure.engine.controllers.hub_app_factory' not in sys.modules\n"
    )
    result = subprocess.run(  # noqa: S603 - fixed argv, this interpreter
        [sys.executable, "-c", probe], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_the_committed_openapi_document_is_what_serve_prints() -> None:
    printed = runner.invoke(Main.app, ["serve", "--openapi"])
    assert printed.exit_code == 0, printed.output
    assert printed.stdout == COMMITTED.read_text(), (
        "docs/reference/hub-api.json is stale: regenerate it with "
        "`vibey serve --openapi > docs/reference/hub-api.json`"
    )
    document = json.loads(printed.stdout)
    assert document["openapi"] == "3.1.0" and document["info"]["version"] == "1"
    # A client generator reads these two: a stable operation name, and a named body.
    assert document["paths"]["/health/live"]["get"]["operationId"] == "health_live"
    assert "Health" in document["components"]["schemas"]


def test_an_undeclared_lan_address_is_refused_before_anything_opens(tmp_path: Path) -> None:
    def refuse() -> Any:
        raise AssertionError("nothing may open")

    command = ServeCommand(
        open_app=refuse,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: tmp_path / "vibey.toml",
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host="0.0.0.0", port=None))  # nosec B104 - refused
    assert getattr(caught.value, "exit_code", None) == 2


def test_serve_prints_the_openapi_document_through_typer(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[tuple[str | None, int | None]] = []

    async def run(*, host: str | None, port: int | None) -> None:
        ran.append((host, port))

    monkeypatch.setattr(Serve.serve_instance(), "run", run)
    result = runner.invoke(Main.app, ["serve", "--host", "127.0.0.1", "--port", "9001"])
    assert result.exit_code == 0, result.output
    assert ran == [("127.0.0.1", 9001)]


def test_doctors_hub_exposure_line(tmp_path: Path) -> None:
    state = tmp_path / "state"
    toml = tmp_path / "vibey.toml"
    command = ServeCommand(config_path=lambda: tmp_path / "absent.toml", user_config=lambda: toml)
    toml.write_text(f"[hub]\nstate_dir = '{state}'\n")
    LocalTokenStore(state).record_serving(
        ServingRecord(host="0.0.0.0", port=8765, pid=os.getpid())  # nosec B104 - a record
    )
    assert command.exposure_line() is False
    toml.write_text(f"[hub]\nstate_dir = '{state}'\nlan = true\n")
    assert command.exposure_line() is True
    toml.write_text("[hub]\nlan = 'yes'\n")
    assert command.exposure_line() is False


# -- against the database -----------------------------------------------------------------


@pytest.fixture
async def _an_empty_database(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = os.environ["VIBEY_TEST_DATABASE_URL"]
    conn = await asyncpg.connect(owner)
    try:
        await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        await conn.execute("CREATE SCHEMA public")
    finally:
        await conn.close()
    await TestDatabaseRoles.from_environ(os.environ).restore(
        owner, BootstrapSupport.migrations_dir()
    )
    monkeypatch.setenv("VIBEY_PG_URL", os.environ["VIBEY_TEST_APP_DATABASE_URL"])


async def _seed(repo: Path) -> tuple[ProjectRecord, UUID, UUID, UUID]:
    """A project with an approval gate, a spending gate and one queued job."""
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create("greeter", repo, max_cycles=3, config={})
        approval = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="approval", prompt="ship it?")
        )
        spend = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="budget_exhausted", prompt="more?")
        )
        job = await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=f"k-{uuid4()}",
                work_item_id="w1",
            )
        )
    return project, approval.gate_id, spend.gate_id, job.id


def _cli_json(*args: str) -> Any:
    result = runner.invoke(Main.app, list(args))
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_hub_speaks_the_clis_contract_end_to_end(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "vibey.toml").write_text('[queue.priority]\nsources = ["vibey-hub"]\n')
    project, approval, spend, job = asyncio.run(_seed(repo))
    pid = project.project_id
    got: dict[str, httpx.Response] = {}

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        auth = {"authorization": f"Bearer {token}"}
        for name, path in {
            "projects": "/api/v1/projects",
            "gates": "/api/v1/gates",
            "project_gates": f"/api/v1/gates?project_id={pid}",
            "status": f"/api/v1/projects/{pid}/status",
            "budget": f"/api/v1/projects/{pid}/budget",
            "queue": f"/api/v1/projects/{pid}/queue",
            "loops": "/api/v1/loops",
            "lanes": "/api/v1/lanes",
            "doctor": "/api/v1/doctor",
            "ready": "/health/ready",
            "unknown": f"/api/v1/projects/{uuid4()}/status",
            "anonymous": "/api/v1/projects",
        }.items():
            got[name] = await client.get(path, headers={} if name == "anonymous" else auth)
        got["answer"] = await client.post(
            f"/api/v1/gates/{approval}/answer",
            headers=auth,
            json={"answer": {"verdict": "accept"}, "request_id": "phone-1"},
        )
        got["replay"] = await client.post(
            f"/api/v1/gates/{approval}/answer",
            headers=auth,
            json={"answer": {"verdict": "accept"}, "request_id": "phone-1"},
        )
        got["again"] = await client.post(
            f"/api/v1/gates/{approval}/answer",
            headers=auth,
            json={"answer": {"verdict": "changes"}, "request_id": "phone-2"},
        )
        got["spend"] = await client.post(
            f"/api/v1/gates/{spend}/answer", headers=auth, json={"answer": {"choice": "resume"}}
        )
        got["bump"] = await client.post(f"/api/v1/projects/{pid}/queue/{job}/bump", headers=auth)
        got["ledger"] = await client.get(
            f"/api/v1/projects/{pid}/ledger?kind=GateAnswered&limit=10", headers=auth
        )
        got["after"] = await client.get(f"/api/v1/projects/{pid}/ledger/after?seq=0", headers=auth)
        got["tail"] = await client.get("/api/v1/lanes/tail?path=/etc/passwd", headers=auth)
        got["rebinding"] = await client.get(
            "/api/v1/projects", headers={**auth, "host": "attacker.example:8765"}
        )

    server = Driven(drive)
    asyncio.run(_command(tmp_path, server).run(host=None, port=None))

    assert server.bound == ("127.0.0.1", 8765)
    assert got["anonymous"].status_code == 401
    assert got["rebinding"].status_code == 421
    assert got["unknown"].status_code == 404
    assert got["ready"].json() == {"status": "ready"}
    # Every read is the CLI's own document for the same data. The gates were read
    # before any answer, so compare against the answer-free listing via its keys.
    assert got["projects"].json()[0]["open_gates"] == 2
    assert {g["gate_id"] for g in got["gates"].json()["gates"]} == {str(approval), str(spend)}
    assert got["project_gates"].json() == got["gates"].json()
    assert got["loops"].json() == _cli_json("loops", "--json")
    # Two reads, two claims: each states its own cutoff and ledger position (the answers
    # below were recorded between them). Everything else is identical.
    from_hub, from_cli = got["status"].json(), _cli_json("status", str(pid), "--json")
    for document in (from_hub, from_cli):
        (claim,) = document["evidence"]
        assert datetime.fromisoformat(claim.pop("cutoff")).utcoffset() is not None
        assert claim.pop("locator").startswith("project, job and engine_health rows; ledger")
    assert from_hub == from_cli
    assert got["budget"].json() == _cli_json("budget", "show", str(pid), "--json")
    assert got["lanes"].json() == {"lanes": []}
    assert [c["name"] for c in got["doctor"].json()["checks"]] == ["database", "hub-exposure"]
    assert got["doctor"].json()["checks"][0]["mark"] == "PASS"
    # The answer goes through the one answering service: recorded under the host, once.
    answered = got["answer"].json()
    assert answered["answered_by"] == "host" and answered["replayed"] is False
    assert got["replay"].json()["replayed"] is True
    assert got["again"].status_code == 409
    assert got["spend"].status_code == 200
    # A bump is requested as the declared source the repository admits.
    assert got["bump"].status_code == 200, got["bump"].text
    assert got["bump"].json()["changed"] is True
    assert got["ledger"].json() == _cli_json(
        "ledger", "search", str(pid), "--kind", "GateAnswered", "--limit", "10", "--json"
    )
    assert got["queue"].json()["project_id"] == str(pid)
    after = got["after"].json()
    assert after["project_id"] == str(pid) and after["events"]
    assert [e["seq"] for e in after["events"]] == list(range(1, after["last_seq"] + 1))
    assert got["tail"].status_code == 404
    assert not (tmp_path / "state" / "serving.json").exists()
    assert [sock.closed for sock in server.sockets] == [True]


class Ordered(Driven):
    """A server that checks the hub's record at each step: none while the port is being
    bound, and one naming the bound socket's own port while serving."""

    def __init__(self, drive: Drive, *, real: bool = False) -> None:
        super().__init__(drive)
        self._real = real
        self.recorded: list[ServingRecord | None] = []

    def bind(self, host: str, port: int) -> list[Any]:
        assert self.state is not None
        self.recorded.append(LocalTokenStore(self.state).serving())
        if not self._real:
            return super().bind(host, port)
        bound = UvicornServer().bind(host, port)
        self.sockets.extend(bound)
        return bound

    async def serve(self, app: FastAPI, *, sockets: Any, tls: Any = None) -> None:
        assert self.state is not None
        record = LocalTokenStore(self.state).serving()
        self.recorded.append(record)
        if self._real:
            assert record is not None
            # The port the record names is the one this hub's socket listens on, now.
            assert record.port == sockets[0].getsockname()[1] != 0
            with socket.create_connection((record.host, record.port), timeout=5):
                pass
        await super().serve(app, sockets=sockets, tls=tls)


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_record_is_written_only_once_the_port_is_bound(tmp_path: Path) -> None:
    """SP-ACP Task 11b, review S-1: the port is bound before `serving.json` names it."""
    server = Ordered(lambda *_: asyncio.sleep(0))
    asyncio.run(_command(tmp_path, server).run(host=None, port=None))
    first, during = server.recorded
    assert first is None
    assert during is not None and (during.host, during.port) == ("127.0.0.1", 8765)


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_a_real_loopback_bind_on_port_0_is_the_port_the_record_names(tmp_path: Path) -> None:
    server = Ordered(lambda *_: asyncio.sleep(0), real=True)
    asyncio.run(_command(tmp_path, server).run(host=None, port=0))
    first, during = server.recorded
    assert first is None and during is not None and during.port > 0
    assert server.sockets[0].fileno() == -1  # closed once the hub stopped
    assert not (tmp_path / "state" / "serving.json").exists()


def _held(port: int) -> bool:
    """Whether something on this computer still holds `port` on loopback."""
    try:
        with socket.create_server(("127.0.0.1", port)):
            return False
    except OSError:
        return True


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_record_is_cleared_before_the_hubs_port_is_let_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review 1 M-2: uvicorn's shutdown closes the sockets it was handed first, then waits for
    open connections. The hub keeps its own until `serving.json` is cleared, so the record never
    names a port nobody holds: the port is held at the clear, and free only after it."""
    held_at_clear: list[bool] = []
    real_clear = LocalTokenStore.clear_serving

    def clear(self: LocalTokenStore, pid: int) -> None:
        held_at_clear.append(_held(port[0]))
        real_clear(self, pid)

    monkeypatch.setattr(LocalTokenStore, "clear_serving", clear)
    port: list[int] = []

    class Closing(Ordered):
        async def serve(self, app: FastAPI, *, sockets: Any, tls: Any = None) -> None:
            port.append(sockets[0].getsockname()[1])
            for sock in sockets:
                sock.close()  # as uvicorn's shutdown does, first
            assert _held(port[0])  # the hub's own socket still holds it

    asyncio.run(
        _command(tmp_path, Closing(lambda *_: asyncio.sleep(0), real=True)).run(host=None, port=0)
    )
    assert held_at_clear == [True]
    assert not _held(port[0])  # let go once the record was gone


def test_a_port_that_cannot_be_bound_writes_no_record_and_opens_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse() -> Any:
        raise AssertionError("nothing may open")

    class Taken(Driven):
        def bind(self, host: str, port: int) -> list[Any]:
            raise OSError(48, "Address already in use")

    server = Taken(lambda *_: asyncio.sleep(0))
    command = _command(tmp_path, server)
    command._open_app = refuse  # type: ignore[assignment]
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 1
    assert not (tmp_path / "state" / "serving.json").exists()
    assert "could not listen on 127.0.0.1:8765: Address already in use" in capsys.readouterr().err


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_a_repository_that_does_not_admit_the_hub_refuses_its_bump(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    project, _, _, job = asyncio.run(_seed(repo))
    got: dict[str, httpx.Response] = {}

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        got["bump"] = await client.post(
            f"/api/v1/projects/{project.project_id}/queue/{job}/bump",
            headers={"authorization": f"Bearer {token}"},
        )

    asyncio.run(_command(tmp_path, Driven(drive)).run(host=None, port=None))
    assert got["bump"].status_code == 403


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_an_advertisement_that_fails_leaves_no_record(tmp_path: Path) -> None:
    """Review 2: the mDNS registration runs after the record is written; when it fails (a name
    taken on the network, no multicast) the record is cleared all the same."""

    class Refusing(Advertiser):
        async def advertise(self, **fields: Any) -> "Advertiser":
            raise RuntimeError("NonUniqueNameException")

    server = Driven(lambda *_: asyncio.sleep(0))
    command = _command(tmp_path, server, "lan = true\nport = 9100\n", Refusing())
    with pytest.raises(RuntimeError, match="NonUniqueName"):
        asyncio.run(command.run(host="192.168.1.20", port=None))
    assert not (tmp_path / "state" / "serving.json").exists()
    assert server.app is None  # never served


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_a_declared_lan_answers_this_computers_names(tmp_path: Path) -> None:
    got: dict[str, httpx.Response] = {}

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        auth = {"authorization": f"Bearer {token}"}
        got["name"] = await client.get(
            "/api/v1/projects", headers={**auth, "host": "studio.local:9100"}
        )
        got["declared"] = await client.get(
            "/api/v1/projects", headers={**auth, "host": "hub.example:9100"}
        )

    server = Driven(drive)
    advertiser = Advertiser()
    command = _command(
        tmp_path, server, "lan = true\nport = 9100\nnames = ['hub.example']\n", advertiser
    )
    asyncio.run(command.run(host="192.168.1.20", port=None))
    assert server.bound == ("192.168.1.20", 9100)
    assert got["name"].status_code == 200 and got["declared"].status_code == 200
    # A declared LAN is served over the hub's own certificate, and announced with it.
    assert server.tls is not None and server.tls.cert_path.exists()
    assert advertiser.adverts == [
        {
            "instance": "studio",
            "server": "studio",
            "port": 9100,
            "addresses": ["192.168.1.20"],
            "fingerprint": server.tls.fingerprint,
            "api_version": "1",
        }
    ]
    assert advertiser.closed == 1


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_a_lan_with_no_address_to_announce_says_so_and_serves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class NamesOnly:
        def names(self, bound: str) -> frozenset[str]:
            return frozenset({"studio.local"})

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        return None

    server = Driven(drive)
    advertiser = Advertiser()
    command = _command(tmp_path, server, "lan = true\nagent_scopes = []\n", advertiser)
    command._names = NamesOnly()
    asyncio.run(command.run(host="studio.local", port=9101))
    assert advertiser.adverts == [] and server.tls is not None
    assert not (tmp_path / "state" / "agent.token").exists()
    assert "no LAN address to advertise" in capsys.readouterr().out


async def test_a_database_that_does_not_answer_is_not_ready(tmp_path: Path) -> None:
    class Broken:
        async def get_latest(self) -> None:
            raise OSError("down")

    resources = AppResources.__new__(AppResources)
    object.__setattr__(resources, "projects", Broken())
    probes = CliHubProbes(
        resources=resources,
        settings=HubSettings(state_dir=tmp_path),
        store=LocalTokenStore(tmp_path),
        lanes=LaneScanner(engines=[], roots=[], now=lambda: 0.0),
    )
    assert await probes.ready() is False
    doctor = await probes.doctor()
    assert isinstance(doctor, dict)
    assert doctor["checks"][0]["mark"] == "FAIL"


async def test_the_openapi_only_app_is_never_ready() -> None:
    assert await ServeCommand._never_ready() is False


def test_a_config_or_token_that_cannot_be_used_exits_cleanly(tmp_path: Path) -> None:
    state = tmp_path / "state"
    state.mkdir(mode=0o755)
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{state}'\n")
    command = ServeCommand(
        server=Driven(lambda *_: asyncio.sleep(0)), config_path=lambda: tmp_path / "vibey.toml"
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 1
    (tmp_path / "vibey.toml").write_text("[hub]\nlan = 'yes'\n")
    with pytest.raises(Exception) as bad:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(bad.value, "exit_code", None) == 2


def test_a_run_key_that_cannot_be_used_exits_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse() -> Any:
        raise AssertionError("nothing may open")

    state = tmp_path / "state"
    LocalTokenStore(state).run_key()
    (state / "run.key").write_bytes(b"truncated")
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{state}'\n")
    command = ServeCommand(
        open_app=refuse,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: tmp_path / "vibey.toml",
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 1
    assert "32-byte key" in capsys.readouterr().err


async def test_the_openapi_only_app_never_listens() -> None:
    with pytest.raises(RuntimeError):
        await ServeCommand._never_connect()


def test_a_second_hub_is_refused_while_one_holds_the_lock(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One hub per user (#1186): the second says who holds it and opens nothing."""

    def refuse() -> Any:
        raise AssertionError("nothing may open")

    state = tmp_path / "state"
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{state}'\n")
    first = ServeLock(state)
    assert first.acquire() is True
    command = ServeCommand(
        open_app=refuse,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: tmp_path / "vibey.toml",
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 1
    assert f"already running on this computer (pid {os.getpid()})" in capsys.readouterr().err
    first.release()


def test_a_second_hub_is_refused_even_when_the_holder_wrote_no_pid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class Held:
        def acquire(self) -> bool:
            return False

        def holder(self) -> int | None:
            return None

        def release(self) -> None:
            raise AssertionError("a lock never held is never released")

    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{tmp_path / 'state'}'\n")
    command = ServeCommand(
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: tmp_path / "vibey.toml",
        lock=lambda _: Held(),
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 1
    assert "already running on this computer:" in capsys.readouterr().err


def test_an_acp_table_the_hub_cannot_read_stops_it_before_anything_opens(
    tmp_path: Path,
) -> None:
    """`[acp] sessions_max` bounds what the hub keeps, so a bad value is refused by name."""

    def refuse() -> Any:
        raise AssertionError("nothing may open")

    toml = tmp_path / "vibey.toml"
    toml.write_text("[acp]\nsessions_max = 0\n")
    command = ServeCommand(
        open_app=refuse,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: toml,
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 2


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_hub_keeps_acp_sessions_within_the_declared_caps(tmp_path: Path) -> None:
    got: dict[str, httpx.Response] = {}
    first = "00000000-0000-4000-8000-000000000001"
    second = "00000000-0000-4000-8000-000000000002"

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        auth = {"authorization": f"Bearer {token}"}
        got["first"] = await client.post(
            "/api/v1/acp/sessions", headers=auth, json={"session_id": first, "cwd": "/work"}
        )
        got["second"] = await client.post(
            "/api/v1/acp/sessions", headers=auth, json={"session_id": second, "cwd": "/work"}
        )
        got["listed"] = await client.get("/api/v1/acp/sessions", headers=auth)

    asyncio.run(
        _command(tmp_path, Driven(drive), "\n[acp]\nsessions_max = 1\n").run(host=None, port=None)
    )
    assert got["first"].status_code == 201, got["first"].text
    assert got["second"].status_code == 507 and "sessions_max" in got["second"].json()["detail"]
    assert [s["session_id"] for s in got["listed"].json()["sessions"]] == [first]


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_an_editor_only_acp_key_never_stops_the_hub(tmp_path: Path) -> None:
    """The hub reads only `[acp] sessions_max` and `session_events_max`; a mistake in any key
    the editor reads stays the editor's to report."""
    got: dict[str, httpx.Response] = {}

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        got["ready"] = await client.get("/health/ready")

    asyncio.run(
        _command(tmp_path, Driven(drive), "\n[acp]\nreject_words = 3\nmodes = ['nope']\n").run(
            host=None, port=None
        )
    )
    assert got["ready"].json() == {"status": "ready"}


def test_a_wrong_web_setting_stops_the_hub_before_anything_opens(tmp_path: Path) -> None:
    """`[web]` bounds what the hub may fetch, so a bad value is refused by name (ADR-0102)."""

    def refuse() -> Any:
        raise AssertionError("nothing may open")

    toml = tmp_path / "vibey.toml"
    toml.write_text("[web]\nallow_hosts = ['*.example.com']\n")
    command = ServeCommand(
        open_app=refuse,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: toml,
    )
    with pytest.raises(Exception) as caught:
        asyncio.run(command.run(host=None, port=None))
    assert getattr(caught.value, "exit_code", None) == 2


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_hub_serves_web_tools_under_the_persons_web_settings_narrowed_by_the_folders(
    tmp_path: Path,
) -> None:
    """The person's own file sets `[web]`; the folder the hub started in may only tighten it. With
    no project there is no ledger to record a use in, so nothing is fetched."""
    got: dict[str, httpx.Response] = {}
    mine = tmp_path / "me" / "vibey.toml"
    mine.parent.mkdir()
    mine.write_text("[web]\nfetches_per_hour = 2\nsearches_per_hour = 5\n")

    async def drive(client: httpx.AsyncClient, token: str) -> None:
        auth = {"authorization": f"Bearer {token}"}
        body = {"url": "https://docs.example/"}
        got["first"] = await client.post("/api/v1/web/fetch", headers=auth, json=body)
        got["second"] = await client.post("/api/v1/web/fetch", headers=auth, json=body)
        got["search"] = await client.post("/api/v1/web/search", headers=auth, json={"query": "q"})

    state = tmp_path / "state"
    (tmp_path / "vibey.toml").write_text(
        f"[hub]\nstate_dir = '{state}'\n[web]\nfetches_per_hour = 1\nsearches_per_hour = 500\n"
    )
    server = Driven(drive)
    server.state = state
    command = ServeCommand(
        server=server,
        names=Names(),
        config_path=lambda: tmp_path / "vibey.toml",
        advertiser=Advertiser(),
        user_config=lambda: mine,
    )
    asyncio.run(command.run(host=None, port=None))
    assert got["first"].status_code == 503
    assert "no project ledger" in got["first"].json()["detail"]
    # The folder lowered the person's fetch budget of two to one.
    assert got["second"].status_code == 429
    assert "fetches_per_hour = 1" in got["second"].json()["detail"]
    assert got["search"].status_code == 503


@pytest.mark.integration
@pytest.mark.usefixtures("_an_empty_database")
def test_the_hub_admits_an_engine_sessions_token_to_web_search_and_nothing_else(
    tmp_path: Path,
) -> None:
    """`vibey serve` asks the session registry in its own `[hub] state_dir` last, after the
    host, the devices and the agent (SP-LOOPS Phase 6, Task 3). A session's token reaches web
    search (503 here only because there is no project ledger to record the use in), is refused
    403 by every other route, and a token no session holds proves nothing."""
    got: dict[str, httpx.Response] = {}
    token = "sess-serve-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    run = uuid4()

    async def drive(client: httpx.AsyncClient, host_token: str) -> None:
        assert server.state is not None
        SessionRegistry(server.state).record(
            SessionTokenLookup.digest(token),
            SessionPrincipal(name=f"session:{run}", run_id=run, expires_at=time.time() + 3600),
        )
        auth = {"authorization": f"Bearer {token}"}
        got["search"] = await client.post("/api/v1/web/search", headers=auth, json={"query": "q"})
        got["projects"] = await client.get("/api/v1/projects", headers=auth)
        got["unknown"] = await client.get(
            "/api/v1/projects", headers={"authorization": "Bearer sess-nobody"}
        )

    server = Driven(drive)
    asyncio.run(_command(tmp_path, server).run(host=None, port=None))
    assert got["search"].status_code == 503
    assert "no project ledger" in got["search"].json()["detail"]
    assert got["projects"].status_code == 403
    assert got["unknown"].status_code == 401


def test_the_hub_composes_the_persons_run_inputs_over_its_open_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hub's run-input routes (ADR-0108) read the person's own `[inputs]` limits, each time
    an input is added, and the store the same table names: `run_inputs_limits` is handed over as
    the limits callable, not called when the hub starts."""
    from vibey.application.engine.services.hub_inputs_service import HubInputsService
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport

    seen: dict[str, object] = {}
    resources = AppResources.__new__(AppResources)

    def fake_service(given: object, limits: object) -> object:
        seen["resources"], seen["limits"] = given, limits
        return object()

    monkeypatch.setattr(BootstrapSupport, "run_inputs_service", fake_service)
    service = ServeCommand._person_inputs(resources)  # type: ignore[arg-type]
    assert isinstance(service, HubInputsService)
    assert seen == {"resources": resources, "limits": BootstrapSupport.run_inputs_limits}


def test_a_hub_that_cannot_start_says_why_with_the_errors_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`vibey mcp` quotes a stopped hub from its coded lines: a raw traceback left it
    saying only "no hub is running"."""

    def unmigrated() -> Any:
        raise SchemaNotMigrated(["0029_engine_health_auth_detail"])

    command = ServeCommand(
        open_app=unmigrated,
        server=Driven(lambda *_: asyncio.sleep(0)),
        config_path=lambda: tmp_path / "vibey.toml",
    )
    (tmp_path / "vibey.toml").write_text(f"[hub]\nstate_dir = '{tmp_path / 'state'}'\n")

    with pytest.raises(typer.Exit) as caught:
        asyncio.run(command.run(host=None, port=0))

    assert caught.value.exit_code == Errors.EXIT_BLOCKED
    assert "(E0060: run `vibey explain E0060`)" in capsys.readouterr().err
