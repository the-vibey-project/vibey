# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The real process seams, against the operating system or a scripted one."""

import asyncio
import os
import signal
import socket
from pathlib import Path

import pytest

from vibey.infrastructure.qwenloop.services.loopback_port_allocator import LoopbackPortAllocator
from vibey.infrastructure.qwenloop.services.server_process_group import ServerProcessGroup
from vibey.infrastructure.qwenloop.services.server_process_spawner import ServerProcessSpawner


@pytest.mark.parametrize(
    ("raised", "expected"), [(None, True), (PermissionError, True), (ProcessLookupError, False)]
)
def test_alive_reads_the_operating_systems_answer(
    raised: type[Exception] | None, expected: bool
) -> None:
    def kill(_pid: int, signum: int) -> None:
        assert signum == 0
        if raised is not None:
            raise raised

    assert ServerProcessGroup(kill=kill).alive(7) is expected


def test_signal_goes_to_the_group() -> None:
    sent: list[tuple[int, int]] = []
    ServerProcessGroup(killpg=lambda pid, signum: sent.append((pid, signum))).signal(7, 15)
    assert sent == [(7, 15)]


def test_the_allocator_hands_out_a_port_that_can_be_bound() -> None:
    port = LoopbackPortAllocator().free_port()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
        assert sock.getsockname() == ("127.0.0.1", port)


async def test_the_spawner_starts_a_group_leader_writing_to_the_log(tmp_path: Path) -> None:
    log_path = tmp_path / "server.log"
    with log_path.open("ab") as log:
        pid = await ServerProcessSpawner().spawn(
            ("/bin/sh", "-c", "echo up; echo warm >&2; sleep 30"), log=log
        )
    try:
        assert os.getpgid(pid) == pid
        for _ in range(100):
            if "warm" in log_path.read_text():
                break
            await asyncio.sleep(0.05)
        assert log_path.read_text().split() == ["up", "warm"]
    finally:
        os.killpg(pid, signal.SIGKILL)
