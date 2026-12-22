# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A scripted cloud CLI, standing at the `CommandExecutorInterface` seam of the cloud adapters."""

from collections.abc import Mapping

from vibey.infrastructure.engine.models.command_result import CommandResult


class ScriptedCloudCli:
    """Answers each program (`openstack`, `az`) with its scripted result or exception, and
    records every argv. A program with no script is a test that ran more than it meant to."""

    def __init__(self, answers: Mapping[str, CommandResult | BaseException] | None = None) -> None:
        self._answers = dict(answers or {})
        self.calls: list[tuple[str, ...]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        answer = self._answers[argv[0]]
        if isinstance(answer, BaseException):
            raise answer
        return answer
