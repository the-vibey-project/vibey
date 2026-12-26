# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Process execution, executable lookup, the interpreter prefix and the group kill in memory."""

import asyncio
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from vibey.infrastructure.engine.models.command_result import CommandResult


class ScriptedCommandExecutor:
    """Implements `CommandExecutorInterface`: the longest scripted argv prefix wins.

    An unscripted argv is a command not found, unless `default` says otherwise.
    """

    def __init__(
        self,
        responses: Mapping[tuple[str, ...], CommandResult | BaseException] | None = None,
        *,
        default: CommandResult | None = None,
    ) -> None:
        self._responses = dict(responses or {})
        self._default = default
        self.calls: list[tuple[str, ...]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        matches = [prefix for prefix in self._responses if argv[: len(prefix)] == prefix]
        if not matches:
            missing = CommandResult(127, "", f"{argv[0]}: command not found")
            return self._default or missing
        response = self._responses[max(matches, key=len)]
        if isinstance(response, BaseException):
            raise response
        return response


class ScriptedSyncCommandRunner:
    """Implements `SyncCommandRunnerInterface`, scripted as `ScriptedCommandExecutor` is."""

    def __init__(
        self, responses: Mapping[tuple[str, ...], CommandResult | BaseException] | None = None
    ) -> None:
        self._responses = dict(responses or {})
        self._timeouts: set[tuple[str, ...]] = set()
        self.calls: list[tuple[str, ...]] = []
        self.envs: list[Mapping[str, str] | None] = []

    def timeout_on(self, prefix: tuple[str, ...]) -> None:
        self._timeouts.add(prefix)

    def run(
        self, argv: tuple[str, ...], *, timeout: float, env: Mapping[str, str] | None = None
    ) -> CommandResult:
        self.calls.append(argv)
        self.envs.append(env)
        if any(argv[: len(prefix)] == prefix for prefix in self._timeouts):
            raise subprocess.TimeoutExpired(argv, timeout)
        matches = [prefix for prefix in self._responses if argv[: len(prefix)] == prefix]
        if not matches:
            return CommandResult(127, "", f"{argv[0]}: command not found")
        response = self._responses[max(matches, key=len)]
        if isinstance(response, BaseException):
            raise response
        return response


class FakeExecutableLocator:
    def __init__(self, paths: Mapping[str, str]) -> None:
        self._paths = dict(paths)

    def which(self, name: str) -> str | None:
        return self._paths.get(name)


class FakeInterpreterPrefix:
    def __init__(self, prefix: str, base_prefix: str) -> None:
        self._prefix = prefix
        self._base_prefix = base_prefix

    def prefix(self) -> str:
        return self._prefix

    def base_prefix(self) -> str:
        return self._base_prefix


class RecordingProcessGroupKiller:
    def __init__(self, refuse: BaseException | None = None) -> None:
        self._refuse = refuse
        self.calls: list[tuple[int, int]] = []

    def killpg(self, pid: int, sig: int) -> None:
        self.calls.append((pid, sig))
        if self._refuse is not None:
            raise self._refuse


class ScriptedProcess:
    """Implements `SpawnedProcessInterface`: says what it was built to say, then exits.

    With `hang` it runs until `terminate()` or `kill()`, or until a test sets
    `returncode`. `pid` is above any pid a machine hands out, so a signal that reaches
    the real kernel by mistake finds nothing.
    """

    def __init__(
        self,
        *,
        lines: Sequence[bytes] = (),
        stderr: bytes = b"",
        exit_code: int = 0,
        hang: bool = False,
        pid: int = 2**22 + 1,
        wait_error: BaseException | None = None,
    ) -> None:
        self._out = b"".join(lines)
        self._err = stderr
        self._exit_code = exit_code
        self._hang = hang
        self._wait_error = wait_error
        self._ended = asyncio.Event()
        self.pid = pid
        self.returncode: int | None = None
        self.stdout: asyncio.StreamReader | None = None
        self.stderr: asyncio.StreamReader | None = None
        self.terminated = False
        self.killed = False

    def attach(self, stdout: int | TextIO, stderr: int | TextIO) -> None:
        """What a spawn does with the streams it was asked for: a pipe is read from the
        process, a file is written to."""
        self.stdout = self._stream(stdout, self._out)
        self.stderr = self._stream(stderr, self._err)

    @staticmethod
    def _stream(target: int | TextIO, data: bytes) -> asyncio.StreamReader | None:
        if target == asyncio.subprocess.PIPE:
            reader = asyncio.StreamReader()
            reader.feed_data(data)
            reader.feed_eof()
            return reader
        if not isinstance(target, int):
            target.write(data.decode())
            target.flush()
        return None

    async def wait(self) -> int:
        if self._wait_error is not None:
            raise self._wait_error
        if self.returncode is None and self._hang:
            await self._ended.wait()
        if self.returncode is None:
            self.returncode = self._exit_code
        return self.returncode

    async def communicate(self) -> tuple[bytes, bytes]:
        await self.wait()
        out = b"" if self.stdout is None else await self.stdout.read()
        err = b"" if self.stderr is None else await self.stderr.read()
        return out, err

    def terminate(self) -> None:
        self.terminated = True
        self._end(-15)

    def kill(self) -> None:
        self.killed = True
        self._end(-9)

    def _end(self, code: int) -> None:
        if self.returncode is None:
            self.returncode = code
        self._ended.set()


@dataclass(frozen=True)
class SpawnRecord:
    argv: tuple[str, ...]
    env: Mapping[str, str]
    cwd: Path | None
    start_new_session: bool


class ScriptedProcessSpawner:
    """Implements `AsyncioProcessSpawnerInterface`: the longest scripted argv prefix wins.

    Each prefix is scripted with a factory, so every spawn gets a process of its own.
    An unscripted argv raises `FileNotFoundError`, as spawning a missing binary does.
    """

    def __init__(
        self,
        scripts: Mapping[tuple[str, ...], Callable[[], ScriptedProcess] | BaseException],
    ) -> None:
        self._scripts = dict(scripts)
        self.spawns: list[SpawnRecord] = []
        self.processes: list[ScriptedProcess] = []

    async def spawn(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str],
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None,
        start_new_session: bool,
    ) -> ScriptedProcess:
        command = tuple(argv)
        self.spawns.append(SpawnRecord(command, dict(env), cwd, start_new_session))
        matches = [prefix for prefix in self._scripts if command[: len(prefix)] == prefix]
        if not matches:
            raise FileNotFoundError(2, "No such file or directory", command[0])
        script = self._scripts[max(matches, key=len)]
        if isinstance(script, BaseException):
            raise script
        process = script()
        process.attach(stdout, stderr)
        self.processes.append(process)
        return process
