# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Process execution, executable lookup, the interpreter prefix and the group kill in memory."""

import subprocess
from collections.abc import Mapping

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

    def timeout_on(self, prefix: tuple[str, ...]) -> None:
        self._timeouts.add(prefix)

    def run(self, argv: tuple[str, ...], *, timeout: float) -> CommandResult:
        self.calls.append(argv)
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
