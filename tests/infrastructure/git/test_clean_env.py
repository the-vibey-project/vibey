# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import os
from pathlib import Path
from typing import Any

import pytest

from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.clean_git_env_subprocess_executor_interface import (
    CleanGitEnvSubprocessExecutorInterface,
)


def _program(tmp_path: Path, name: str, body: str) -> str:
    """A real executable for a test to run: hermetic, and nothing is patched."""
    path = tmp_path / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return str(path)


async def test_cancelled_error_terminates_and_reaps_subprocess(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    program = _program(tmp_path, "git", f"echo $$ > '{pid_file}'; exec sleep 30")
    spawned = asyncio.Event()

    async def spawn(*argv: str, **options: Any) -> asyncio.subprocess.Process:
        process = await asyncio.create_subprocess_exec(*argv, **options)
        spawned.set()
        return process

    executor = CleanGitEnvSubprocessExecutor(spawn=spawn)
    running = asyncio.create_task(executor.execute((program, "status")))
    # The waiter resumes only once `execute` has suspended again, which after the spawn is
    # inside `communicate()`: a cancel from here on lands in the lines under test.
    async with asyncio.timeout(10):
        await spawned.wait()
        while not (pid_file.exists() and pid_file.read_text().strip()):
            await asyncio.sleep(0.01)

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    with pytest.raises(ProcessLookupError):  # terminated and reaped
        os.kill(int(pid_file.read_text()), 0)


def test_every_git_call_switches_off_hooks_and_the_fsmonitor_before_the_subcommand() -> None:
    executor = CleanGitEnvSubprocessExecutor()

    argv = executor.neutralised(("git", "-C", "/repo", "merge", "x"))

    assert argv[0] == "git"
    assert argv[1:5] == CleanGitEnvSubprocessExecutor.NEUTRALISING_OPTIONS
    assert (
        "-c",
        f"core.hooksPath={os.devnull}",
        "-c",
        "core.fsmonitor=false",
    ) == CleanGitEnvSubprocessExecutor.NEUTRALISING_OPTIONS
    assert argv[5:] == ("-C", "/repo", "merge", "x")
    assert executor.neutralised(("/usr/bin/git", "status"))[0] == "/usr/bin/git"


@pytest.mark.parametrize("argv", [(), ("az", "account", "show"), ("sh", "-c", "git status")])
def test_the_git_executor_runs_git_only(argv: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="git only"):
        CleanGitEnvSubprocessExecutor().neutralised(argv)


def test_the_git_environment_is_the_system_basics_and_no_machine_wide_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in {
        "VIBEY_PG_URL": "postgresql://vibey:secret@db/vibey",
        "PGPASSWORD": "secret",
        "GH_TOKEN": "ghp_secret",
        "GIT_DIR": "/elsewhere/.git",
        "HOME": "/home/worker",
    }.items():
        monkeypatch.setenv(name, value)
    seen: dict[str, str] = {}

    class Recording:
        def build(self) -> dict[str, str]:
            return seen

    default = CleanGitEnvSubprocessExecutor()._environment.build()
    assert default["GIT_CONFIG_NOSYSTEM"] == "1"
    assert default["HOME"] == "/home/worker"
    assert not {n for n in default if n.startswith(("VIBEY_", "PG", "GIT_DIR"))}
    assert "GH_TOKEN" not in default
    assert CleanGitEnvSubprocessExecutor.GIT_ENVIRONMENT_OVERLAY == {"GIT_CONFIG_NOSYSTEM": "1"}
    assert CleanGitEnvSubprocessExecutor(Recording())._environment.build() is seen


def test_the_executor_declares_its_interface() -> None:
    assert isinstance(CleanGitEnvSubprocessExecutor(), CleanGitEnvSubprocessExecutorInterface)
