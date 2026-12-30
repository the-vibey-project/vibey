# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs a declared setup step once per commit of a checkout, remembered in its git dir."""

import hashlib
import shlex
from pathlib import Path

from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.infrastructure.engine.services.interfaces.git_checkout_setup_interface import (
    GitCheckoutSetupInterface,
)


class GitCheckoutSetup(GitCheckoutSetupInterface):
    """The setup command runs through the gate runner, so it gets the gates' environment,
    container and time limit. The note of its success lives in the checkout's git
    directory, which an engine confined to the worktree cannot write."""

    LOCATE = ("git", "rev-parse", "--absolute-git-dir", "HEAD")

    def __init__(self, gates: GateRunnerInterface) -> None:
        self._gates = gates

    async def ensure(self, directory: Path, command: str) -> GateResult | None:
        located = await self._gates.run(GitCheckoutSetup.LOCATE, cwd=directory)
        lines = located.stdout.split("\n") if located.returncode == 0 else []
        marker: Path | None = None
        if len(lines) >= 2 and lines[0]:
            name = hashlib.sha256(f"{directory}\0{command}".encode()).hexdigest()[:12]
            marker = Path(lines[0]) / f"vibey-setup-{name}"
            if marker.is_file() and marker.read_text(encoding="utf-8") == lines[1]:
                return None
        result = await self._gates.run(tuple(shlex.split(command)), cwd=directory)
        if result.returncode != 0:
            return result
        if marker is not None:
            marker.write_text(lines[1], encoding="utf-8")
        return None
