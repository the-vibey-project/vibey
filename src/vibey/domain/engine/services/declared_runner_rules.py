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

    def runner_for(self, declared: DeclaredRunner, command: str) -> DeclaredRunner:
        """The runner a command belongs to, by the test command it starts with (the longest
        wins). Any other command is the default runner's."""
        try:
            words = shlex.split(command)
        except ValueError:
            return declared  # the gate itself will say what is wrong with it
        return self._matched(declared, words) or declared

    def house_rule(self, runner: DeclaredRunner) -> str:
        directory = self._where(runner)
        rule = (
            "Verification runs in a clean checkout of this branch, holding only committed "
            f"files, from {directory}. "
        )
        if runner.others:
            rule += "The project has these test runners: "
            rule += "; ".join(self._described(each) for each in runner.every if each.test_command)
            rule += ". Each may install the project's locked dependencies. "
        elif runner.test_command:
            rule += (
                f"Run tests with `{runner.test_command}`, which may install the project's locked "
                "dependencies. "
            )
        else:
            rule += "Nothing else is installed: no pip install. "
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
        commands = [f"`{each.test_command}`" for each in runner.every if each.test_command]
        if commands:
            rule += (
                f" Every test command in verification.commands starts with {' or '.join(commands)}."
            )
        for each in runner.every:
            if each.test_command and each.usage:
                rule += f" How `{each.test_command}` is used: {each.usage}"
            if each.accepts:
                rule += (
                    f" After `{each.test_command}` comes one of: {', '.join(each.accepts)}; "
                    "nothing else is accepted."
                )
        if runner.others or runner.working_directory:
            rule += (
                " A command runs in its runner's directory: write every path in it relative to "
                "that directory; files_touched_hint stays relative to the repository root."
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
                if problem := self.problem(runner, words):
                    found.append(f"item {item.item_id!r} verification {command!r} {problem}")
        return tuple(found)

    def problem(self, runner: DeclaredRunner, words: list[str]) -> str | None:
        if any(w.split("=")[0] == "--cov-fail-under" for w in words) and not any(
            w.split("=")[0] == "--cov" for w in words
        ):
            return (
                "sets a coverage floor that measures nothing: pytest-cov needs "
                "--cov=<source> beside --cov-fail-under"
            )
        matched = self._matched(runner, words)
        owner = matched or runner
        directory = owner.working_directory
        if directory and any(
            word == directory or word.startswith(f"{directory}/") for word in words
        ):
            return f"names {directory}/, but it already runs there: write paths relative to it"
        if matched is not None:
            prefix = shlex.split(matched.test_command)
            following = words[len(prefix) : len(prefix) + 1]
            if matched.accepts and (not following or following[0] not in matched.accepts):
                return (
                    f"is not a form `{matched.test_command}` accepts: after it comes one of "
                    f"{', '.join(matched.accepts)}"
                )
            return None
        program = PlanReferenceChecker().program_words(words)
        for each in runner.every:
            tools = [w for w in shlex.split(each.test_command) if not w.startswith("-")]
            if not tools:
                continue
            tool = posixpath.basename(tools[-1])
            direct = bool(program) and posixpath.basename(program[0]) == tool
            if (direct and tool != DeclaredRunnerRules.SHELL_BUILTIN) or program[1:3] == [
                "-m",
                tool,
            ]:
                return f"runs {tool} without the project's runner `{each.test_command}`"
        return None

    @staticmethod
    def _matched(declared: DeclaredRunner, words: list[str]) -> DeclaredRunner | None:
        matching = [
            (len(prefix), each)
            for each in declared.every
            if (prefix := shlex.split(each.test_command)) and words[: len(prefix)] == prefix
        ]
        return max(matching, key=lambda pair: pair[0])[1] if matching else None

    @staticmethod
    def _where(runner: DeclaredRunner) -> str:
        return (
            f"`{runner.working_directory}/`" if runner.working_directory else "the repository root"
        )

    def _described(self, runner: DeclaredRunner) -> str:
        area = f"{runner.area}: " if runner.area else ""
        return f"{area}`{runner.test_command}`, run from {self._where(runner)}"
