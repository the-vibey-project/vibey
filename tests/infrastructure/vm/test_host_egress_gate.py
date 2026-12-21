# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import socket
import sys
from pathlib import Path

import pytest

from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.infrastructure.engine.models.egress_gate_error import EgressGateError
from vibey.infrastructure.engine.services.host_egress_gate import HostEgressGate
from vibey.infrastructure.engine.services.interfaces.egress_gate_lifecycle_interface import (
    EgressGateLifecycleInterface,
)


def _script(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "gate.py"
    path.write_text(body)
    return path


UP = "import sys, time\nprint('egress gate up: allow=[]', flush=True)\ntime.sleep(60)\n"


async def test_the_gate_comes_up_and_stops(tmp_path: Path) -> None:
    gate = HostEgressGate(
        EgressPolicy.parse(["github.com"]),
        gate_script=_script(tmp_path, UP),
        pick_port=lambda: 4999,
    )
    assert isinstance(gate, EgressGateLifecycleInterface)
    endpoint = await gate.ensure()
    assert endpoint.proxy == "host.lima.internal:4999"
    assert await gate.ensure() is endpoint
    await gate.stop()
    await gate.stop()  # nothing left to stop, and nothing raised


async def test_the_environment_is_exactly_the_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_SECRET_DSN", "postgres://x")
    out = tmp_path / "env.txt"
    script = _script(
        tmp_path,
        f"import os, time\nopen({str(out)!r}, 'w').write(repr(sorted(os.environ)))\n"
        "print('egress gate up', flush=True)\ntime.sleep(60)\n",
    )
    gate = HostEgressGate(EgressPolicy.parse(["a.com"]), gate_script=script, pick_port=lambda: 4997)
    await gate.ensure()
    await gate.stop()
    names = eval(out.read_text())  # noqa: S307 - the file was written a line above
    assert "VIBEY_SECRET_DSN" not in names
    assert {"EGRESS_ALLOW", "EGRESS_MODEL_GATE", "EGRESS_PROXY_PORT"} <= set(names)


async def test_lines_before_the_ready_line_are_skipped(tmp_path: Path) -> None:
    body = "print('starting', flush=True)\n" + UP
    gate = HostEgressGate(EgressPolicy.parse([]), gate_script=_script(tmp_path, body))
    endpoint = await gate.ensure()
    assert endpoint.proxy.startswith("host.lima.internal:")
    await gate.stop()


async def test_a_gate_that_exits_first_is_an_error(tmp_path: Path) -> None:
    gate = HostEgressGate(EgressPolicy.parse([]), gate_script=_script(tmp_path, "pass\n"))
    with pytest.raises(EgressGateError, match="did not come up"):
        await gate.ensure()


async def test_a_gate_that_never_speaks_times_out_and_is_killed(tmp_path: Path) -> None:
    gate = HostEgressGate(
        EgressPolicy.parse([]),
        gate_script=_script(tmp_path, "import time\ntime.sleep(60)\n"),
        wait_seconds=0.3,
    )
    with pytest.raises(EgressGateError, match="did not come up"):
        await gate.ensure()
    assert gate._process is None  # noqa: SLF001


async def test_a_gate_that_ignores_terminate_is_killed(tmp_path: Path) -> None:
    body = (
        "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "print('egress gate up', flush=True)\ntime.sleep(60)\n"
    )
    gate = HostEgressGate(
        EgressPolicy.parse([]), gate_script=_script(tmp_path, body), stop_grace_seconds=0.3
    )
    await gate.ensure()
    process = gate._process  # noqa: SLF001
    assert process is not None
    await gate.stop()
    assert process.returncode is not None


def test_a_free_port_is_one_that_can_be_bound() -> None:
    port = HostEgressGate.free_port()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
        assert probe.getsockname()[1] == port


async def test_the_shipped_gate_script_is_found_and_serves(tmp_path: Path) -> None:
    gate = HostEgressGate(EgressPolicy.parse(["example.com"]), python=sys.executable)
    endpoint = await gate.ensure()
    try:
        host, _, port = endpoint.proxy.rpartition(":")
        assert host == "host.lima.internal"
        reader, writer = await asyncio.open_connection("127.0.0.1", int(port))
        writer.write(b"CONNECT not-listed.test:443 HTTP/1.1\r\n\r\n")
        await writer.drain()
        assert b"403" in await reader.readline()
        writer.close()
    finally:
        await gate.stop()
