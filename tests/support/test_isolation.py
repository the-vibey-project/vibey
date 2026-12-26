# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A default-tier test that reaches an outside service fails at the attempt (#402).

An audit hook cannot be removed, so each test installs a guard of its own and leaves it
disarmed.
"""

from __future__ import annotations

import socket
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.isolation import OutsideServiceBlocked, OutsideServiceGuard


@pytest.fixture(autouse=True)
def _outside_service_guard() -> None:
    """The session's guard stays disarmed here, so only each test's own guard is under test."""


def _guard() -> OutsideServiceGuard:
    guard = OutsideServiceGuard(
        forbidden_executables=frozenset({"forbidden-cli"}),
        forbidden_unix_socket_names=(".s.PGSQL.",),
    )
    guard.install()
    guard.install()
    return guard


def test_a_non_loopback_connect_is_blocked_while_armed() -> None:
    guard = _guard()

    with socket.socket() as sock, guard.armed("t::a"), pytest.raises(OutsideServiceBlocked):
        sock.connect(("192.0.2.1", 9))


def test_a_host_name_is_blocked_and_loopback_is_allowed() -> None:
    guard = _guard()
    with socket.socket() as listener, socket.socket() as sock:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        with guard.armed("t::b"):
            sock.connect(("127.0.0.1", listener.getsockname()[1]))
        with guard.armed("t::b"), pytest.raises(OutsideServiceBlocked):
            sys.audit("socket.connect", sock, ("db.example", 5432))


def test_localhost_by_name_is_allowed() -> None:
    """`sock.connect` returning is the proof; the peer is asserted so it is checked."""
    guard = _guard()
    with socket.socket() as listener, socket.socket() as sock:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        with guard.armed("t::c"):
            sock.connect(("localhost", listener.getsockname()[1]))
        assert sock.getpeername() == listener.getsockname()


def test_nothing_is_blocked_while_disarmed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # an AF_UNIX path has a short length limit
    _guard()

    with socket.socket(socket.AF_UNIX) as sock, pytest.raises(FileNotFoundError):
        sock.connect(".s.PGSQL.5432")


def test_a_postgres_unix_socket_is_blocked_and_another_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    guard = _guard()

    armed = guard.armed("t::d")
    with socket.socket(socket.AF_UNIX) as sock, armed, pytest.raises(OutsideServiceBlocked):
        sock.connect(".s.PGSQL.5432")
    again = guard.armed("t::d")
    with socket.socket(socket.AF_UNIX) as sock, again, pytest.raises(FileNotFoundError):
        sock.connect("hub.sock")


def test_a_forbidden_executable_is_blocked_and_the_interpreter_is_not() -> None:
    guard = _guard()

    with guard.armed("t::e"):
        subprocess.run([sys.executable, "-c", ""], check=True)
        with pytest.raises(OutsideServiceBlocked):
            subprocess.run(["/usr/local/bin/forbidden-cli"], check=True)


def test_a_program_a_test_wrote_is_a_fake_whatever_its_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = tmp_path / "forbidden-cli"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    guard = _guard()

    with guard.armed("t::g"):
        by_name = subprocess.run(["forbidden-cli"], check=False)
        by_path = subprocess.run([str(fake)], check=False)
        by_env = subprocess.run(["forbidden-cli"], env={"PATH": str(tmp_path)}, check=False)

    assert [by_name.returncode, by_path.returncode, by_env.returncode] == [0, 0, 0]


def test_the_message_names_the_test_the_target_and_the_remedy() -> None:
    guard = _guard()

    with guard.armed("tests/x.py::test_y"), pytest.raises(OutsideServiceBlocked) as blocked:
        subprocess.run(["forbidden-cli"], check=True)

    assert str(blocked.value) == (
        "tests/x.py::test_y reached forbidden-cli in the default tier: use the fake from "
        "tests/fakes (see tests/fakes/registry.py), or mark the test integration"
    )


def test_disarm_happens_even_when_the_body_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    guard = _guard()

    with pytest.raises(KeyError), guard.armed("t::f"):
        raise KeyError("body")

    with socket.socket(socket.AF_UNIX) as sock, pytest.raises(FileNotFoundError):
        sock.connect(".s.PGSQL.5432")


def test_the_configuration_is_read_from_pyproject() -> None:
    guard = OutsideServiceGuard.from_pyproject()

    assert {"docker", "psql", "claude", "codex"} <= guard.forbidden_executables
    assert guard.forbidden_unix_socket_names == (".s.PGSQL.",)
