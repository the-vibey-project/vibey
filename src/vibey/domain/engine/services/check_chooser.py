# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Choose a direct build's check: the person's, the project's, the repository's, or one the
work has to write (pure)."""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Final

from vibey.domain.engine.models.check_choice import CheckChoice
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.services.interfaces.check_chooser_interface import CheckChooserInterface


class CheckChooser(CheckChooserInterface):
    SCRIPT: Final = "scripts/vibey-check.sh"

    PROVE_IT: Final = (
        "Add a test that fails without your change and passes with it: the check passing on "
        "its own proves nothing about new work."
    )

    def choose(
        self,
        *,
        explicit: Sequence[str],
        declared: DeclaredRunner,
        exists: Callable[[str], bool],
        read: Callable[[str], str | None],
        missing: Callable[[tuple[str, ...]], tuple[str, ...]],
    ) -> CheckChoice:
        if explicit:
            return CheckChoice(tuple(explicit), "flag")
        if commands := self._declared(declared):
            return CheckChoice(commands, "gates", (CheckChooser.PROVE_IT,))
        directory = declared.working_directory

        def here(path: str) -> str:
            return posixpath.join(directory, path) if directory else path

        for command in self._candidates(here, exists, read):
            if not missing((command.split()[0],)):
                return CheckChoice((command,), "detected", (CheckChooser.PROVE_IT,))
        script = here(CheckChooser.SCRIPT)
        note = (
            f"The check does not exist yet. Create {script}: a POSIX shell script that exits "
            "non-zero unless the task is done, runs your new test, and is committed."
        )
        return CheckChoice(
            (f"bash {CheckChooser.SCRIPT}",), "written", (note, CheckChooser.PROVE_IT), (script,)
        )

    @staticmethod
    def _declared(declared: DeclaredRunner) -> tuple[str, ...]:
        return tuple(
            f"{each.test_command} {each.accepts[0]}" if each.accepts else each.test_command
            for each in declared.every
            if each.test_command
        )

    def _candidates(
        self,
        here: Callable[[str], str],
        exists: Callable[[str], bool],
        read: Callable[[str], str | None],
    ) -> tuple[str, ...]:
        found: list[str] = []
        if exists(here(CheckChooser.SCRIPT)):
            found.append(f"bash {CheckChooser.SCRIPT}")
        if self._uses_pytest(here, exists, read):
            found.append("uv run pytest" if exists(here("uv.lock")) else "pytest")
        if self._npm_test(read(here("package.json"))):
            found.append("npm test")
        if exists(here("Cargo.toml")):
            found.append("cargo test")
        if exists(here("go.mod")):
            found.append("go test ./...")
        if re.search(r"^test:", read(here("Makefile")) or "", re.MULTILINE):
            found.append("make test")
        return tuple(found)

    @staticmethod
    def _uses_pytest(
        here: Callable[[str], str],
        exists: Callable[[str], bool],
        read: Callable[[str], str | None],
    ) -> bool:
        if exists(here("pytest.ini")) or exists(here("tests/conftest.py")):
            return True
        return "pytest" in (read(here("pyproject.toml")) or "")

    @staticmethod
    def _npm_test(raw: str | None) -> bool:
        if raw is None:
            return False
        try:
            document = json.loads(raw)
        except ValueError:
            return False
        scripts = document.get("scripts") if isinstance(document, Mapping) else None
        test = scripts.get("test") if isinstance(scripts, Mapping) else None
        return isinstance(test, str) and "no test specified" not in test
