# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The process fakes, and the real executors against this test's own interpreter (#420)."""

import json
import signal
import subprocess
import sys

import pytest

from tests.fakes.process import (
    FakeExecutableLocator,
    FakeInterpreterPrefix,
    RecordingProcessGroupKiller,
    ScriptedCommandExecutor,
    ScriptedSyncCommandRunner,
)
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.async_subprocess_executor import AsyncSubprocessExecutor
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interpreter_prefix import InterpreterPrefix
from vibey.infrastructure.engine.services.process_group_killer import ProcessGroupKiller
from vibey.infrastructure.engine.services.sync_command_runner import (
    SyncCommandRunner,
)


async def test_scripted_executor_longest_prefix_wins_and_unknown_is_127() -> None:
    executor = ScriptedCommandExecutor(
        {("az",): CommandResult(1, "", ""), ("az", "group"): CommandResult(0, "g", "")}
    )

    assert (await executor.execute(("az", "group", "show"))).stdout == "g"
    assert (await executor.execute(("az", "account"))).returncode == 1
    assert await executor.execute(("gh", "pr")) == CommandResult(127, "", "gh: command not found")
    assert executor.calls == [("az", "group", "show"), ("az", "account"), ("gh", "pr")]


async def test_scripted_executor_raises_what_it_was_given() -> None:
    executor = ScriptedCommandExecutor({("az",): OSError("boom")})

    with pytest.raises(OSError, match="boom"):
        await executor.execute(("az",))


def test_sync_runner_can_time_out_on_cue() -> None:
    runner = ScriptedSyncCommandRunner({("brew",): CommandResult(0, "ok", "")})
    runner.timeout_on(("brew", "install"))

    assert runner.run(("brew", "list"), timeout=1).stdout == "ok"
    with pytest.raises(subprocess.TimeoutExpired):
        runner.run(("brew", "install", "x"), timeout=1)


def test_locator_prefix_and_killer_fakes() -> None:
    locator = FakeExecutableLocator({"docker": "/usr/bin/docker"})
    interpreter = FakeInterpreterPrefix("/repo/.venv", "/usr")
    killer = RecordingProcessGroupKiller()
    refusing = RecordingProcessGroupKiller(refuse=ProcessLookupError())

    killer.killpg(7, signal.SIGKILL)
    with pytest.raises(ProcessLookupError):
        refusing.killpg(8, signal.SIGKILL)

    assert (locator.which("docker"), locator.which("podman")) == ("/usr/bin/docker", None)
    assert (interpreter.prefix(), interpreter.base_prefix()) == ("/repo/.venv", "/usr")
    assert (killer.calls, refusing.calls) == ([(7, signal.SIGKILL)], [(8, signal.SIGKILL)])


def test_the_production_seams_read_this_machine() -> None:
    interpreter = InterpreterPrefix()

    assert (interpreter.prefix(), interpreter.base_prefix()) == (sys.prefix, sys.base_prefix)
    assert ExecutableLocator().which("no-such-executable-420") is None
    with pytest.raises(ProcessLookupError):
        ProcessGroupKiller().killpg(2**22 + 1, 0)


async def test_real_async_executor_runs_this_interpreter() -> None:
    script = "import sys; print('o'); print('e', file=sys.stderr); sys.exit(3)"

    result = await AsyncSubprocessExecutor().execute((sys.executable, "-c", script))

    assert result == CommandResult(3, "o\n", "e\n")


def test_real_sync_runner_reports_the_result_and_times_out() -> None:
    runner = SyncCommandRunner()
    script = "import json; print(json.dumps(1))"

    assert json.loads(runner.run((sys.executable, "-c", script), timeout=30).stdout) == 1
    with pytest.raises(subprocess.TimeoutExpired):
        runner.run((sys.executable, "-c", "import time; time.sleep(5)"), timeout=0.2)
