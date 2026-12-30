# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs a declared setup step once per commit of a checkout, remembered in memory."""

import shlex
from pathlib import Path

from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.infrastructure.engine.services.interfaces.git_checkout_setup_interface import (
    GitCheckoutSetupInterface,
)


class GitCheckoutSetup(GitCheckoutSetupInterface):
    """The setup command runs through the gate runner, so it gets the gates' environment,
    container and time limit.

    What has been set up is remembered in this process and nowhere on disk: the engine
    writes the worktree, including its `.git` pointer, so a note kept there could be aimed
    at any file the worker can write. A restarted worker runs the setup once more."""

    LOCATE = ("git", "rev-parse", "HEAD")

    def __init__(self, gates: GateRunnerInterface) -> None:
        self._gates = gates
        self._ready: dict[tuple[Path, str], tuple[str, int]] = {}

    async def ensure(self, directory: Path, command: str) -> GateResult | None:
        state = await self._state(directory)
        if state is not None and self._ready.get((directory, command)) == state:
            return None
        result = await self._gates.run(tuple(shlex.split(command)), cwd=directory)
        if result.returncode != 0:
            return result
        if state is not None:
            self._ready[(directory, command)] = state
        return None

    async def _state(self, directory: Path) -> tuple[str, int] | None:
        """The commit checked out, and when this checkout was made: a worktree removed and
        added again at the same commit has lost what the setup installed."""
        located = await self._gates.run(GitCheckoutSetup.LOCATE, cwd=directory)
        if located.returncode != 0:
            return None
        for folder in (directory, *directory.parents):
            pointer = folder / ".git"
            if pointer.exists():
                made = pointer.lstat()
                return (
                    located.stdout.strip(),
                    made.st_ino if pointer.is_dir() else made.st_mtime_ns,
                )
        return None
