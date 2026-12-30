# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The words and checks that follow from `[gates] test_command`, `working_directory` and
`services` (pure)."""

import posixpath
import shlex
from collections.abc import Sequence
from typing import Final

from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.interfaces.declared_runner_rules_interface import (
    DeclaredRunnerRulesInterface,
)
from vibey.domain.engine.services.plan_reference_checker import PlanReferenceChecker


class DeclaredRunnerRules(DeclaredRunnerRulesInterface):
    SHELL_BUILTIN: Final = "test"
    """`test -f x` is the shell's, not `npm test`'s, so this name alone proves nothing."""

    def house_rule(self, runner: DeclaredRunner) -> str:
        directory = (
            f"`{runner.working_directory}/`" if runner.working_directory else "the repository root"
        )
        rule = (
            "Verification runs in a clean checkout of this branch, holding only committed "
            f"files, from {directory}. "
        )
        rule += (
            f"Run tests with `{runner.test_command}`, which may install the project's locked "
            "dependencies. "
            if runner.test_command
            else "Nothing else is installed: no pip install. "
        )
        if runner.services:
            rule += f"These services are running: {', '.join(runner.services)}. "
            if runner.env_allow:
                rule += (
                    "Their connection settings are in these environment variables: "
                    f"{', '.join(runner.env_allow)}. "
                )
            rule += "Need no other service or network"
        else:
            rule += "Need no service or network"
        return (
            rule + ", and install nothing globally. If a test needs a service not listed "
            "here, say so; do not fake it."
        )

    def plan_rule(self, runner: DeclaredRunner) -> str:
        rule = self.house_rule(runner)
        if runner.test_command:
            rule += (
                f" Every test command in verification.commands starts with `{runner.test_command}`."
            )
        if runner.working_directory:
            rule += (
                " Write every path in a command relative to "
                f"`{runner.working_directory}/`; files_touched_hint stays relative to the "
                "repository root."
            )
        return rule

    def violations(self, runner: DeclaredRunner, items: Sequence[WorkItem]) -> tuple[str, ...]:
        found: list[str] = []
        for item in items:
            for command in item.verification.commands:
                try:
                    words = shlex.split(command)
                except ValueError:
                    continue  # the gate itself will say what is wrong with it
                if problem := self._problem(runner, words):
                    found.append(f"item {item.item_id!r} verification {command!r} {problem}")
        return tuple(found)

    def _problem(self, runner: DeclaredRunner, words: list[str]) -> str | None:
        directory = runner.working_directory
        if directory and any(
            word == directory or word.startswith(f"{directory}/") for word in words
        ):
            return f"names {directory}/, but it already runs there: write paths relative to it"
        prefix = shlex.split(runner.test_command)
        tools = [word for word in prefix if not word.startswith("-")]
        if not tools or words[: len(prefix)] == prefix:
            return None
        tool = posixpath.basename(tools[-1])
        program = PlanReferenceChecker().program_words(words)
        direct = bool(program) and posixpath.basename(program[0]) == tool
        if (direct and tool != DeclaredRunnerRules.SHELL_BUILTIN) or program[1:3] == ["-m", tool]:
            return f"runs {tool} without the project's runner `{runner.test_command}`"
        return None
