# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""At container isolation a gate command runs in the same box as the session that wrote the code
it checks. A fake launcher stands in for docker: it returns a real, runnable argv, so the runner's
own spawning, timeout and cancellation are exercised for real."""

import asyncio
import contextlib
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner


class Launcher:
    def __init__(self, command: list[str]) -> None:
        self.command = command
        self.wrapped: list[tuple[tuple[str, ...], str, Path, dict[str, str]]] = []
        self.killed: list[str] = []

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        self.wrapped.append((tuple(argv), run_id, worktree, dict(env)))
        return self.command

    async def kill(self, run_id: str) -> None:
        self.killed.append(run_id)


def _runner(launcher: Launcher, **kwargs: float) -> SubprocessGateRunner:
    return SubprocessGateRunner(**kwargs).with_launcher(launcher)  # type: ignore[arg-type]


async def test_a_gate_command_runs_through_the_launcher_not_on_the_host(tmp_path: Path) -> None:
    launcher = Launcher([sys.executable, "-c", "print('in the box')"])
    result = await _runner(launcher).run(("pytest", "-q"), cwd=tmp_path)
    assert (result.returncode, result.stdout.strip()) == (0, "in the box")
    argv, run_id, worktree, env = launcher.wrapped[0]
    assert argv == ("pytest", "-q") and worktree == tmp_path
    assert run_id.startswith("gate-") and "PATH" in env


async def test_the_launcher_gets_the_gates_allow_listed_environment_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_PG_URL", "postgres://secret")
    monkeypatch.setenv("SOME_OTHER", "x")
    launcher = Launcher([sys.executable, "-c", "pass"])
    await _runner(launcher).run(("true",), cwd=tmp_path)
    env = launcher.wrapped[0][3]
    assert "VIBEY_PG_URL" not in env and "SOME_OTHER" not in env


async def test_vibeys_own_git_diff_stays_on_the_host(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    launcher = Launcher([sys.executable, "-c", "print('WRONG')"])
    result = await _runner(launcher).run(("git", "diff", "HEAD"), cwd=tmp_path)
    assert launcher.wrapped == [] and "WRONG" not in result.stdout


async def test_a_gate_cannot_pass_itself_off_as_the_host_command(tmp_path: Path) -> None:
    launcher = Launcher([sys.executable, "-c", "pass"])
    await _runner(launcher).run(("git", "diff", "HEAD", "--", "evil"), cwd=tmp_path)
    await _runner(launcher).run(("git", "diff"), cwd=tmp_path)
    assert len(launcher.wrapped) == 2


async def test_a_timeout_removes_the_container_as_well_as_killing_the_client(
    tmp_path: Path,
) -> None:
    launcher = Launcher([sys.executable, "-c", "import time; time.sleep(60)"])
    result = await _runner(launcher, timeout_seconds=0.5, kill_grace_seconds=1).run(
        ("slow",), cwd=tmp_path
    )
    assert result.returncode == 124
    assert launcher.killed == [launcher.wrapped[0][1]]


async def test_cancellation_removes_the_container_and_reraises(tmp_path: Path) -> None:
    started = tmp_path / "started"
    launcher = Launcher(["/bin/sh", "-c", f"touch {started}; sleep 60"])
    task = asyncio.ensure_future(
        _runner(launcher, kill_grace_seconds=1).run(("slow",), cwd=tmp_path)
    )
    while not started.exists():  # the shell is up and the runner is waiting on it
        await asyncio.sleep(0.002)
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    assert task.cancelled()
    assert launcher.killed == [launcher.wrapped[0][1]]


async def test_a_cancel_during_the_spawn_still_kills_the_group_and_the_container(
    tmp_path: Path,
) -> None:
    # The child is running before `create_subprocess_exec` returns. A cancel in that window
    # must still reach it: the handle is waited for, never abandoned.
    spawned: list[asyncio.subprocess.Process] = []
    started, release = asyncio.Event(), asyncio.Event()

    async def held(*argv: str, **kwargs: Any) -> asyncio.subprocess.Process:
        spawned.append(await asyncio.create_subprocess_exec(*argv, **kwargs))
        started.set()
        await release.wait()
        return spawned[0]

    launcher = Launcher([sys.executable, "-c", "import time; time.sleep(60)"])
    runner = SubprocessGateRunner(kill_grace_seconds=1, spawn=held).with_launcher(
        launcher  # type: ignore[arg-type]
    )
    task = asyncio.ensure_future(runner.run(("slow",), cwd=tmp_path))
    await started.wait()
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert launcher.killed == [launcher.wrapped[0][1]]
    assert spawned[0].returncode is not None


async def test_a_second_cancel_during_the_spawn_recovery_still_cleans_up(tmp_path: Path) -> None:
    spawned: list[asyncio.subprocess.Process] = []
    started, release = asyncio.Event(), asyncio.Event()

    async def held(*argv: str, **kwargs: Any) -> asyncio.subprocess.Process:
        spawned.append(await asyncio.create_subprocess_exec(*argv, **kwargs))
        started.set()
        await release.wait()
        return spawned[0]

    launcher = Launcher([sys.executable, "-c", "import time; time.sleep(60)"])
    runner = SubprocessGateRunner(kill_grace_seconds=1, spawn=held).with_launcher(
        launcher  # type: ignore[arg-type]
    )
    task = asyncio.ensure_future(runner.run(("slow",), cwd=tmp_path))
    await started.wait()
    task.cancel()
    await asyncio.sleep(0)  # the runner is now recovering, waiting for the handle
    task.cancel()
    await asyncio.sleep(0)
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert launcher.killed == [launcher.wrapped[0][1]]
    assert spawned[0].returncode is not None


@pytest.mark.parametrize("how", ["cancel", "timeout"])
async def test_a_cancel_during_the_removal_does_not_abandon_it(tmp_path: Path, how: str) -> None:
    removing, release = asyncio.Event(), asyncio.Event()

    class Slow(Launcher):
        async def kill(self, run_id: str) -> None:
            removing.set()
            await release.wait()
            await super().kill(run_id)

    launcher = Slow([sys.executable, "-c", "import time; time.sleep(60)"])
    timeout = 0.2 if how == "timeout" else 60
    task = asyncio.ensure_future(
        _runner(launcher, timeout_seconds=timeout, kill_grace_seconds=1).run(
            ("slow",), cwd=tmp_path
        )
    )
    if how == "cancel":
        while not launcher.wrapped:
            await asyncio.sleep(0.002)
        task.cancel()
    await removing.wait()
    task.cancel()
    await asyncio.sleep(0)
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert launcher.killed == [launcher.wrapped[0][1]]


async def test_a_container_runtime_that_cannot_start_is_a_failing_gate(tmp_path: Path) -> None:
    launcher = Launcher(["/nonexistent/boxrun", "run"])
    result = await _runner(launcher).run(("pytest",), cwd=tmp_path)
    assert result.returncode == 127 and "could not start" in result.stderr


async def test_a_removal_that_fails_never_hides_the_gates_own_result(tmp_path: Path) -> None:
    class Broken(Launcher):
        async def kill(self, run_id: str) -> None:
            raise OSError("daemon gone")

    launcher = Broken([sys.executable, "-c", "import time; time.sleep(60)"])
    result = await _runner(launcher, timeout_seconds=0.5, kill_grace_seconds=1).run(
        ("slow",), cwd=tmp_path
    )
    assert result.returncode == 124


def test_without_container_isolation_the_runner_is_returned_unchanged() -> None:
    runner = SubprocessGateRunner()
    assert ContainerIsolation(None).applied_to_gates(runner) is runner


def test_with_container_isolation_the_runner_is_a_copy_that_uses_the_launcher() -> None:
    runner = SubprocessGateRunner()
    launcher = Launcher([])
    boxed = ContainerIsolation(launcher).applied_to_gates(runner)  # type: ignore[arg-type]
    assert boxed is not runner and boxed._launcher is launcher and runner._launcher is None
