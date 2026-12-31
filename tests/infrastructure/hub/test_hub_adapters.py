# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's smaller adapters: `[hub]`, the host token, lanes, exposure, the server.

Each reads or writes real files in a temporary directory; nothing here needs a network
or a database.
"""

import errno
import json
import os
import socket
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi import FastAPI

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.agent_token_authenticator import (
    AgentTokenAuthenticator,
)
from vibey.infrastructure.engine.controllers.hub_exposure_check import HubExposureCheck
from vibey.infrastructure.engine.controllers.hub_settings_loader import HubSettingsLoader
from vibey.infrastructure.engine.controllers.lane_scanner import LaneScanner
from vibey.infrastructure.engine.controllers.local_names import LocalNames
from vibey.infrastructure.engine.controllers.local_token_authenticator import (
    LocalTokenAuthenticator,
)
from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport
from vibey.infrastructure.engine.controllers.uvicorn_server import UvicornServer
from vibey.infrastructure.engine.models.authenticator import Authenticator
from vibey.infrastructure.engine.models.exposure_finding import ExposureFinding
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.lane_engine import LaneEngine
from vibey.infrastructure.engine.models.serving_record import ServingRecord
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
    HubAuthenticatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_exposure_check_interface import (
    HubExposureCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_server_interface import HubServerInterface
from vibey.infrastructure.engine.services.interfaces.hub_settings_loader_interface import (
    HubSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.lane_scanner_interface import (
    LaneScannerInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_names_interface import (
    LocalNamesInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_token_store_interface import (
    LocalTokenStoreInterface,
)

NOW = 1_800_000_000.0


def _request(**headers: str) -> HubRequest:
    return HubRequest(method="GET", path="/", query="", headers=headers, body=b"")


def test_every_adapter_meets_its_declared_seam(tmp_path: Path) -> None:
    assert isinstance(HubSettingsLoader(), HubSettingsLoaderInterface)
    assert isinstance(LocalTokenStore(tmp_path), LocalTokenStoreInterface)
    assert isinstance(LocalTokenAuthenticator("x"), HubAuthenticatorInterface)
    assert isinstance(HubExposureCheck(), HubExposureCheckInterface)
    assert isinstance(LaneScanner(engines=[], roots=[], now=lambda: NOW), LaneScannerInterface)
    assert isinstance(UvicornServer(), HubServerInterface)
    assert isinstance(LocalNames(), LocalNamesInterface)


# --- [hub] ------------------------------------------------------------------------------


def test_no_file_and_no_table_declare_nothing(tmp_path: Path) -> None:
    loader = HubSettingsLoader()
    assert loader.load(tmp_path / "missing.toml") == HubSettings()
    (tmp_path / "vibey.toml").write_text('[project]\nname = "x"\n')
    settings = loader.load(tmp_path / "vibey.toml")
    assert (
        settings.lan is False
        and settings.port == SettingsSupport.DEFAULT_PORT
        and settings.names == frozenset()
    )
    assert settings.state_dir.name == "hub" and settings.lane_roots == ()
    # No device may start a project unless the host says where (ADR-0091).
    assert settings.projects_root is None


def test_a_declared_table_is_read(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text(
        "[hub]\nlan = true\nport = 9000\nnames = [' Studio.local ']\n"
        f"state_dir = '{tmp_path}/state'\nlane_roots = ['{tmp_path}/lanes']\n"
        f"projects_root = '{tmp_path}/projects'\n"
    )
    settings = HubSettingsLoader().load(tmp_path / "vibey.toml")
    assert settings == HubSettings(
        lan=True,
        port=9000,
        names=frozenset({"studio.local"}),
        state_dir=tmp_path / "state",
        lane_roots=(tmp_path / "lanes",),
        projects_root=tmp_path / "projects",
    )


@pytest.mark.parametrize(
    ("table", "where"),
    [
        ("lna = true", "hub"),
        ('lan = "yes"', "hub.lan"),
        ("port = 0", "hub.port"),
        ("port = true", "hub.port"),
        ('port = "80"', "hub.port"),
        ("names = ['']", "hub.names"),
        ("names = 'a'", "hub.names"),
        ("state_dir = 3", "hub.state_dir"),
        ("lane_roots = [3]", "hub.lane_roots"),
        ("projects_root = 3", "hub.projects_root"),
        # A device must never reach a folder by a relative path.
        ("projects_root = 'projects'", "hub.projects_root"),
    ],
)
def test_a_malformed_table_is_refused_never_read_as_undeclared(
    tmp_path: Path, table: str, where: str
) -> None:
    (tmp_path / "vibey.toml").write_text(f"[hub]\n{table}\n")
    with pytest.raises(ConfigError) as caught:
        HubSettingsLoader().load(tmp_path / "vibey.toml")
    assert caught.value.path == where


def test_an_unreadable_or_invalid_file_is_refused(tmp_path: Path) -> None:
    (tmp_path / "bad.toml").write_text("[hub\n")
    with pytest.raises(ConfigError, match="not valid TOML"):
        HubSettingsLoader().load(tmp_path / "bad.toml")
    (tmp_path / "dir.toml").mkdir()
    with pytest.raises(ConfigError, match="cannot be read"):
        HubSettingsLoader().load(tmp_path / "dir.toml")
    (tmp_path / "scalar.toml").write_text("hub = 3\n")
    with pytest.raises(ConfigError, match="must be a table"):
        HubSettingsLoader().load(tmp_path / "scalar.toml")


# --- the host token and the runtime record ----------------------------------------------


def test_the_token_is_made_once_owner_only_and_then_reused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path / "hub")
    token = store.token()
    assert len(token) >= 40
    assert store.token() == token
    assert (tmp_path / "hub" / "token").stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "hub").stat().st_mode & 0o777 == 0o700


def test_a_token_others_can_read_is_refused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    store.token()
    (tmp_path / "token").chmod(0o644)
    with pytest.raises(PermissionError, match="open to other accounts"):
        store.token()


def test_the_run_key_is_made_once_owner_only_and_then_reused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path / "hub")
    key = store.run_key()
    assert len(key) == 32
    assert store.run_key() == key
    assert (tmp_path / "hub" / "run.key").stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "hub").stat().st_mode & 0o777 == 0o700
    assert key != store.token().encode()


def test_a_run_key_others_can_read_is_refused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    store.run_key()
    (tmp_path / "run.key").chmod(0o644)
    with pytest.raises(PermissionError, match="open to other accounts"):
        store.run_key()


def test_a_symlinked_run_key_is_never_followed(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path / "hub")
    store.run_key()
    (tmp_path / "hub" / "run.key").unlink()
    (tmp_path / "planted").write_bytes(b"k" * 32)
    (tmp_path / "planted").chmod(0o600)
    (tmp_path / "hub" / "run.key").symlink_to(tmp_path / "planted")
    with pytest.raises(OSError):
        store.run_key()


def test_a_run_key_of_another_length_is_refused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    store.run_key()
    (tmp_path / "run.key").write_bytes(b"short")
    with pytest.raises(ValueError, match="32-byte key"):
        store.run_key()


def test_the_runtime_record_round_trips_and_clears(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    assert store.serving() is None
    store.record_serving(ServingRecord(host="127.0.0.1", port=8765, pid=42))
    assert store.serving() == ServingRecord(host="127.0.0.1", port=8765, pid=42)
    assert (tmp_path / "serving.json").stat().st_mode & 0o777 == 0o600
    store.clear_serving()
    store.clear_serving()
    assert store.serving() is None


@pytest.mark.parametrize("content", ["[]", '{"host": "h", "port": "p", "pid": 1}'])
def test_a_malformed_runtime_record_is_not_read_as_none(tmp_path: Path, content: str) -> None:
    (tmp_path / "serving.json").write_text(content)
    with pytest.raises(ValueError):
        LocalTokenStore(tmp_path).serving()


async def test_the_local_token_names_the_host_and_nothing_else_does() -> None:
    authenticator = LocalTokenAuthenticator("secret")
    assert await authenticator.authenticate(_request(authorization="Bearer secret")) is (
        Authenticator.HOST_PRINCIPAL
    )
    assert await authenticator.authenticate(_request(authorization="bearer  secret ")) is (
        Authenticator.HOST_PRINCIPAL
    )
    assert await authenticator.authenticate(_request(authorization="Bearer other")) is None
    assert await authenticator.authenticate(_request(authorization="Token secret")) is None
    assert await authenticator.authenticate(_request()) is None
    assert HubPrincipal(name="host", scopes=frozenset(HubScope)) == Authenticator.HOST_PRINCIPAL
    with pytest.raises(ValueError):
        LocalTokenAuthenticator("")


# --- exposure ---------------------------------------------------------------------------


def _exposure(
    tmp_path: Path, host: str | None, *, lan: bool, pid: int | None = None
) -> ExposureFinding:
    store = LocalTokenStore(tmp_path)
    if host is not None:
        store.record_serving(ServingRecord(host=host, port=8765, pid=pid or os.getpid()))
    return HubExposureCheck().run(HubSettings(lan=lan, state_dir=tmp_path), store)


def test_exposure_passes_loopback_and_a_declared_lan(tmp_path: Path) -> None:
    loopback = _exposure(tmp_path, "127.0.0.1", lan=False)
    declared = _exposure(tmp_path, "192.168.1.20", lan=True)
    assert (loopback.mark, loopback.ok) == ("PASS", True) and "loopback" in loopback.detail
    assert (declared.mark, declared.ok) == ("PASS", True) and "declared" in declared.detail


def test_exposure_fails_an_undeclared_lan(tmp_path: Path) -> None:
    finding = _exposure(tmp_path, "0.0.0.0", lan=False)  # nosec B104 - a record, not a bind
    assert (finding.mark, finding.ok) == ("FAIL", False)
    assert "does not declare [hub] lan = true" in finding.detail


def test_exposure_is_unknown_without_evidence(tmp_path: Path) -> None:
    assert _exposure(tmp_path, None, lan=False).mark == "UNKNOWN"
    stale = _exposure(tmp_path, "0.0.0.0", lan=False, pid=2**22 + 12345)  # nosec B104
    assert (stale.mark, stale.ok) == ("UNKNOWN", True) and "gone" in stale.detail
    (tmp_path / "serving.json").write_text("[]")
    assert HubExposureCheck().run(
        HubSettings(state_dir=tmp_path), LocalTokenStore(tmp_path)
    ).mark == ("UNKNOWN")


def test_a_process_of_another_account_is_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(pid: int, signal: int) -> None:
        raise PermissionError

    monkeypatch.setattr(os, "kill", denied)
    assert HubExposureCheck._alive(1) is True


# --- lanes ------------------------------------------------------------------------------


def _lane(
    cwd: Path, run: str, *, mtime: float, status: str | None = None, raw: str | None = None
) -> Path:
    events = cwd / ".qwenloop" / "runs" / run / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_text('{"type": "turn"}\n')
    os.utime(events, (mtime, mtime))
    if status is not None or raw is not None:
        snapshots = events.parent / "snapshots"
        snapshots.mkdir()
        (snapshots / "latest.json").write_text(
            raw if raw is not None else json.dumps({"status": status})
        )
    return events


def test_lanes_are_found_in_each_root_and_its_children(tmp_path: Path) -> None:
    worktree = tmp_path / "storm" / "lane-a"
    _lane(tmp_path / "storm", "r0", mtime=NOW - 10)
    running = _lane(worktree, "r1", mtime=NOW - 5)
    _lane(worktree, "r2", mtime=NOW - 600)
    _lane(worktree, "r3", mtime=NOW - 30, status="completed")
    _lane(worktree, "r4", mtime=NOW - 40, status="winding_down")
    _lane(worktree, "r5", mtime=NOW - 50, status="thinking")
    _lane(worktree, "r6", mtime=NOW - 55, raw="not json")
    _lane(worktree, "r7", mtime=NOW - 58, raw='{"status": 3}')
    _lane(worktree, "old", mtime=NOW - 3 * 24 * 3600)
    (worktree / ".qwenloop" / "runs" / "empty").mkdir()
    scanner = LaneScanner(
        engines=[LaneEngine("qwenloop", ".qwenloop"), LaneEngine("claudeloop", ".claudeloop")],
        roots=[tmp_path / "storm", tmp_path / "storm", tmp_path / "missing"],
        now=lambda: NOW,
    )
    lanes = scanner.lanes()
    assert [lane["id"] for lane in lanes] == ["r1", "r0", "r3", "r4", "r5", "r6", "r7", "r2"]
    first = lanes[0]
    assert first == {
        "id": "r1",
        "engine": "qwenloop",
        "cwd": str(worktree),
        "events_path": str(running),
        "label": "lane-a · qwenloop",
        "state": "running",
        "outcome": None,
        "offset": len('{"type": "turn"}\n'),
        "last_event_at": NOW - 5,
    }
    by_id = {lane["id"]: lane for lane in lanes}
    assert by_id["r2"]["state"] == "quiet"
    assert (by_id["r3"]["state"], by_id["r3"]["outcome"]) == ("finished", "completed")
    assert by_id["r4"]["outcome"] == "stopped"
    assert by_id["r5"]["state"] == "running" and by_id["r5"]["outcome"] is None
    assert by_id["r6"]["outcome"] is None and by_id["r7"]["outcome"] is None


def test_a_lane_with_no_float_time_sorts_last() -> None:
    assert LaneScanner._last_event({"last_event_at": "x"}) == 0.0


# --- the server and this computer's names ------------------------------------------------


async def test_the_server_runs_uvicorn_without_trusting_proxies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    async def serve(self: uvicorn.Server, sockets: list[socket.socket] | None = None) -> None:
        seen["config"] = self.config

    monkeypatch.setattr(uvicorn.Server, "serve", serve)
    app = FastAPI()
    sockets = UvicornServer().bind("127.0.0.1", 0)
    try:
        await UvicornServer().serve(app, sockets=sockets)
    finally:
        for sock in sockets:
            sock.close()
    config = seen["config"]
    assert config.proxy_headers is False
    assert config.server_header is False and config.app is app


async def test_uvicorn_serves_on_the_sockets_it_is_handed_and_binds_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handed: list[list[socket.socket] | None] = []

    async def serve(self: uvicorn.Server, sockets: list[socket.socket] | None = None) -> None:
        handed.append(sockets)

    monkeypatch.setattr(uvicorn.Server, "serve", serve)
    sockets = UvicornServer().bind("127.0.0.1", 0)
    try:
        await UvicornServer().serve(FastAPI(), sockets=sockets)
    finally:
        for sock in sockets:
            sock.close()
    assert handed == [sockets]


def test_bind_listens_on_loopback_at_once_and_on_the_port_the_system_picked() -> None:
    """A real bind on port 0: the socket is the port's owner and accepts a connection before
    any server runs, so a record written after it names a port the hub already holds."""
    (sock,) = UvicornServer().bind("127.0.0.1", 0)
    with sock:
        host, port = sock.getsockname()[:2]
        assert host == "127.0.0.1" and port > 0
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            pass  # queued by the kernel: the socket listens
        with pytest.raises(OSError):
            UvicornServer().bind("127.0.0.1", port)  # the port is the hub's


def test_a_name_binds_every_address_it_resolves_to_on_one_port() -> None:
    """Review 1 I-5: as uvicorn's own bind did, a name binds each address it resolves to
    (`localhost`: 127.0.0.1, and ::1 where it resolves); with port 0 they share the port the
    first was given, so the record names one port they all hold."""
    sockets = UvicornServer().bind("localhost", 0)
    try:
        ports = {sock.getsockname()[1] for sock in sockets}
        assert len(ports) == 1 and ports != {0}
        families = {sock.family for sock in sockets}
        assert socket.AF_INET in families
    finally:
        for sock in sockets:
            sock.close()


class _FakeSocket:
    made: "list[_FakeSocket]" = []
    refuse: dict[str, int] = {}
    """Addresses whose `bind` fails, with the errno it fails with."""
    no_family: set[int] = set()
    """Families this host does not have: `socket()` fails with EAFNOSUPPORT."""

    def __init__(self, family: int, kind: int, proto: int = 0) -> None:
        if family in _FakeSocket.no_family:
            raise OSError(errno.EAFNOSUPPORT, "Address family not supported by protocol")
        self.family, self.options, self.address, self.closed = family, [], None, False
        _FakeSocket.made.append(self)

    def setsockopt(self, *option: object) -> None:
        self.options.append(option)

    def bind(self, address: tuple[Any, ...]) -> None:
        if address[0] in _FakeSocket.refuse:
            raise OSError(_FakeSocket.refuse[address[0]], "refused")
        self.address = (address[0], address[1] or 5555, *address[2:])

    def listen(self, backlog: int) -> None:
        return None

    def getsockname(self) -> tuple[Any, ...]:
        assert self.address is not None
        return self.address

    def close(self) -> None:
        self.closed = True


def _resolving(monkeypatch: pytest.MonkeyPatch, *addresses: tuple[int, tuple[Any, ...]]) -> None:
    _FakeSocket.made, _FakeSocket.refuse, _FakeSocket.no_family = [], {}, set()
    monkeypatch.setattr(socket, "socket", _FakeSocket)
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [
            (family, socket.SOCK_STREAM, 6, "", sockaddr) for family, sockaddr in addresses
        ],
    )


def test_every_address_after_the_first_takes_the_first_ones_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _resolving(
        monkeypatch,
        (socket.AF_INET6, ("::1", 0, 0, 0)),
        (socket.AF_INET, ("127.0.0.1", 0)),
        (socket.AF_INET, ("127.0.0.1", 0)),  # a duplicate answer is bound once
    )
    sockets = UvicornServer().bind("localhost", 0)
    assert [(s.family, s.address) for s in sockets] == [
        (socket.AF_INET6, ("::1", 5555, 0, 0)),
        (socket.AF_INET, ("127.0.0.1", 5555)),
    ]
    # An IPv6 socket is IPv6 only, so it never collides with the IPv4 one on the same port.
    assert (socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1) in sockets[0].options


@pytest.mark.parametrize("code", [errno.EADDRINUSE, errno.EACCES])
def test_an_address_held_or_forbidden_stops_the_hub_and_leaves_nothing_open(
    monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    """Review 2 R-1: an address another account holds (or may not be had) is never skipped:
    skipping it would let that account answer the hub's clients there."""
    _resolving(monkeypatch, (socket.AF_INET, ("127.0.0.1", 0)), (socket.AF_INET6, ("::1", 0, 0, 0)))
    _FakeSocket.refuse = {"::1": code}
    with pytest.raises(OSError) as caught:
        UvicornServer().bind("localhost", 0)
    assert caught.value.errno == code
    assert len(_FakeSocket.made) == 2 and all(sock.closed for sock in _FakeSocket.made)


def test_a_family_this_host_does_not_have_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    """Review 2 R-1, as asyncio's own bind: `::1 localhost` in /etc/hosts on a host with IPv6
    compiled out or disabled. Nobody can hold an address in a family the host does not have."""
    _resolving(monkeypatch, (socket.AF_INET6, ("::1", 0, 0, 0)), (socket.AF_INET, ("127.0.0.1", 0)))
    _FakeSocket.no_family = {socket.AF_INET6}
    sockets = UvicornServer().bind("localhost", 0)
    assert [(s.family, s.address) for s in sockets] == [(socket.AF_INET, ("127.0.0.1", 5555))]


def test_an_address_this_host_cannot_assign_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    """EADDRNOTAVAIL: IPv6 enabled in the kernel but not on any interface (bpo-30945)."""
    _resolving(monkeypatch, (socket.AF_INET, ("127.0.0.1", 0)), (socket.AF_INET6, ("::1", 0, 0, 0)))
    _FakeSocket.refuse = {"::1": errno.EADDRNOTAVAIL}
    sockets = UvicornServer().bind("localhost", 0)
    assert [s.address for s in sockets] == [("127.0.0.1", 5555)]
    skipped = _FakeSocket.made[1]
    assert skipped.closed and not sockets[0].closed


def test_a_name_whose_every_address_is_skipped_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _resolving(
        monkeypatch,
        (socket.AF_INET6, ("::1", 0, 0, 0)),
        (socket.AF_INET, ("127.0.0.1", 0)),
    )
    _FakeSocket.no_family = {socket.AF_INET6}
    _FakeSocket.refuse = {"127.0.0.1": errno.EADDRNOTAVAIL}
    with pytest.raises(OSError, match="resolves to no address it can bind"):
        UvicornServer().bind("localhost", 0)
    assert all(sock.closed for sock in _FakeSocket.made)


def test_a_name_that_resolves_to_nothing_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _resolving(monkeypatch)
    with pytest.raises(OSError, match="resolves to no address"):
        UvicornServer().bind("nowhere.invalid", 0)


def test_this_computers_names_include_its_mdns_name_and_addresses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "gethostname", lambda: "Studio")
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_: [(0, 0, 0, "", ("192.168.1.20", 0)), (0, 0, 0, "", ("fe80::1", 0, 0, 0))],
    )
    names = LocalNames().names("0.0.0.0")  # nosec B104 - a name, not a bind
    assert names == frozenset({"studio", "studio.local", "192.168.1.20", "fe80::1"})
    monkeypatch.setattr(socket, "gethostname", lambda: "box.local")

    def unresolvable(*_: Any) -> Any:
        raise OSError

    monkeypatch.setattr(socket, "getaddrinfo", unresolvable)
    assert LocalNames().names("192.168.1.30") == frozenset({"box.local", "192.168.1.30"})


def test_a_runtime_record_is_cleared_only_by_the_process_it_names(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    store.clear_serving(pid=1)
    store.record_serving(ServingRecord(host="127.0.0.1", port=8765, pid=42))
    store.clear_serving(pid=7)
    assert store.serving() is not None
    store.clear_serving(pid=42)
    assert store.serving() is None
    (tmp_path / "serving.json").write_text("[]")
    store.clear_serving(pid=42)
    assert (tmp_path / "serving.json").exists()


def test_a_state_directory_of_another_account_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 12345)
    with pytest.raises(PermissionError, match="another account"):
        LocalTokenStore(tmp_path / "hub").token()


def test_a_symlinked_token_is_never_followed(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path / "hub")
    store.token()
    (tmp_path / "hub" / "token").unlink()
    (tmp_path / "planted").write_text("known")
    (tmp_path / "hub" / "token").symlink_to(tmp_path / "planted")
    with pytest.raises(OSError):
        store.token()


# --- the host LLM's key (ADR-0100) ------------------------------------------------------


def test_the_agent_token_is_its_own_key_made_once_owner_only(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path / "hub")
    agent = store.agent_token()
    assert len(agent) >= 40 and agent != store.token()
    assert store.agent_token() == agent
    assert (tmp_path / "hub" / "agent.token").stat().st_mode & 0o777 == 0o600


def test_an_agent_token_others_can_read_is_refused(tmp_path: Path) -> None:
    store = LocalTokenStore(tmp_path)
    store.agent_token()
    (tmp_path / "agent.token").chmod(0o644)
    with pytest.raises(PermissionError, match="open to other accounts"):
        store.agent_token()


async def test_the_agent_token_names_the_agent_with_only_its_scopes() -> None:
    scopes = frozenset({HubScope.VIEW})
    authenticator = AgentTokenAuthenticator("agent-secret", scopes)
    found = await authenticator.authenticate(_request(authorization="Bearer agent-secret"))
    assert found == HubPrincipal(name="agent", scopes=scopes)
    assert HubScope.SPEND not in found.scopes
    assert await authenticator.authenticate(_request(authorization="Bearer secret")) is None
    assert await authenticator.authenticate(_request(authorization="Token agent-secret")) is None
    assert await authenticator.authenticate(_request()) is None
    with pytest.raises(ValueError):
        AgentTokenAuthenticator("", scopes)


def test_the_host_token_does_not_open_the_agent_door_and_the_reverse() -> None:
    import asyncio

    host = LocalTokenAuthenticator("host-secret")
    agent = AgentTokenAuthenticator("agent-secret", HubScopeSupport.AGENT_DEFAULT_SCOPES)
    assert asyncio.run(host.authenticate(_request(authorization="Bearer agent-secret"))) is None
    assert asyncio.run(agent.authenticate(_request(authorization="Bearer host-secret"))) is None


def test_the_agent_ceiling_is_look_answer_and_run_and_never_spend() -> None:
    # `acp_sessions` keeps the agent's own ACP session logs (SP-ACP); `web` searches and reads a
    # public page through the hub (ADR-0102). Neither spends anything.
    assert {
        HubScope.VIEW,
        HubScope.ANSWER,
        HubScope.RUN,
        HubScope.ACP_SESSIONS,
        HubScope.WEB,
    } == HubScopeSupport.AGENT_DEFAULT_SCOPES
    assert HubSettings().agent_scopes == HubScopeSupport.AGENT_DEFAULT_SCOPES


def test_agent_scopes_are_declared_narrowed_or_switched_off(tmp_path: Path) -> None:
    loader = HubSettingsLoader()
    assert loader.from_table({}).agent_scopes == HubScopeSupport.AGENT_DEFAULT_SCOPES
    assert loader.from_table({"agent_scopes": ["View"]}).agent_scopes == {HubScope.VIEW}
    assert loader.from_table({"agent_scopes": []}).agent_scopes == frozenset()
    assert loader.from_table({"agent_scopes": ["view", "spend"]}).agent_scopes == {
        HubScope.VIEW,
        HubScope.SPEND,
    }


@pytest.mark.parametrize("raw", ["view", 3, [3], ["view", None]])
def test_agent_scopes_must_be_a_list_of_names(raw: object) -> None:
    with pytest.raises(ConfigError, match="hub.agent_scopes"):
        HubSettingsLoader().from_table({"agent_scopes": raw})


def test_an_agent_scope_the_hub_does_not_define_is_refused_and_the_list_is_shown() -> None:
    with pytest.raises(ConfigError, match="view, answer, spend, run, bump, workflows"):
        HubSettingsLoader().from_table({"agent_scopes": ["root"]})


def test_a_socket_that_cannot_be_made_for_another_reason_stops_the_hub(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _resolving(monkeypatch, (socket.AF_INET, ("127.0.0.1", 0)))

    def no_descriptors(*args: object) -> socket.socket:
        raise OSError(errno.EMFILE, "Too many open files")

    monkeypatch.setattr(socket, "socket", no_descriptors)
    with pytest.raises(OSError) as caught:
        UvicornServer().bind("127.0.0.1", 0)
    assert caught.value.errno == errno.EMFILE


def test_device_commands_is_off_unless_the_host_says_so(tmp_path: Path) -> None:
    config = tmp_path / "vibey.toml"
    config.write_text("[hub]\n")
    assert HubSettingsLoader().load(config).device_commands is False
    config.write_text("[hub]\ndevice_commands = true\n")
    assert HubSettingsLoader().load(config).device_commands is True
    config.write_text('[hub]\ndevice_commands = "yes"\n')
    with pytest.raises(ConfigError, match="device_commands"):
        HubSettingsLoader().load(config)
