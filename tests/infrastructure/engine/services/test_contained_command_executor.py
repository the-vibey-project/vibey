# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contained executor: its own group, a bounded kill and reap (#283), its own cwd."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.infrastructure.process.escapes import WAIT_HOLDS_THE_PIPES
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.contained_command_executor import (
    ContainedCommandExecutor,
)
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper


def _executor(tmp_path: Path, *, kill_grace_seconds: float = 5.0) -> ContainedCommandExecutor:
    return ContainedCommandExecutor(
        workdir=tmp_path / "work",
        environment=ChildEnvironment(ChildEnvironment.system_environment()),
        timeout_seconds=1.0,
        reaper=ProcessReaper(
            grace_seconds=kill_grace_seconds, event="skills_context_process_not_reaped"
        ),
    )


async def test_a_command_runs_in_the_workdir_and_returns_both_streams(tmp_path: Path) -> None:
    result = await _executor(tmp_path).execute(("/bin/sh", "-c", "pwd; echo no >&2; exit 3"))

    assert result.returncode == 3
    assert Path(result.stdout.strip()) == (tmp_path / "work").resolve()
    assert result.stderr == "no\n"


async def test_run_kills_the_clis_whole_group_on_timeout_and_reraises(tmp_path: Path) -> None:
    """The CLI leads a group of its own, so the kill reaches what it started. A plain
    kill left the background `sleep` holding the pipes, and the wait after it waited
    on the sleep (#283)."""
    import asyncio

    from structlog.testing import capture_logs

    from tests.infrastructure.process.escapes import background_script, dead_within, read_pids

    pidfile = tmp_path / "background.pid"
    executor = _executor(tmp_path)
    loop = asyncio.get_running_loop()

    started = loop.time()
    with capture_logs() as logs, pytest.raises(TimeoutError):
        await executor.execute(("/bin/sh", "-c", background_script(pidfile)))

    # The old kill-then-wait returned only when the 30-second sleep did.
    assert loop.time() - started < 10
    (background,) = await read_pids(pidfile)
    assert await dead_within(background, seconds=5)
    assert not [e for e in logs if e["event"] == "skills_context_process_not_reaped"]


@pytest.mark.skipif(not WAIT_HOLDS_THE_PIPES, reason="wait() ignores held pipes from 3.13")
async def test_run_abandons_the_reap_after_the_grace_when_an_escaped_child_holds_the_pipes(
    tmp_path: Path,
) -> None:
    """No group kill reaches a child that left the group. The executor gives up on the
    reap after `kill_grace_seconds`, logs it, and the timeout still propagates."""
    import asyncio

    from structlog.testing import capture_logs

    from tests.infrastructure.process.escapes import ESCAPE, dead_within, read_pids, release

    pidfile = tmp_path / "escape.pids"
    executor = _executor(tmp_path, kill_grace_seconds=0.2)
    loop = asyncio.get_running_loop()

    started = loop.time()
    with capture_logs() as logs, pytest.raises(TimeoutError):
        await executor.execute((sys.executable, "-c", ESCAPE, str(pidfile), "linger"))
    escaped, cli = await read_pids(pidfile)
    try:
        assert loop.time() - started < 10
        (warning,) = [e for e in logs if e["event"] == "skills_context_process_not_reaped"]
        assert warning["pid"] == cli
        assert warning["kill_grace_seconds"] == 0.2
        assert await dead_within(cli, seconds=5)
    finally:
        await release(escaped)
