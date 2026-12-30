# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whose fault is a gate command that never started (pure)."""

import posixpath
from typing import Final

from vibey.domain.engine.services.interfaces.gate_program_interface import GateProgramInterface


class GateProgram(GateProgramInterface):
    """A program named by a path inside the worktree -- `./scripts/check.sh` -- is the
    work's to provide, so it is repaired like any failing gate. Everything else (a bare
    name, a path outside, an installed environment) only the operator can provide."""

    ENVIRONMENT_DIRECTORIES: Final = frozenset({".venv", "venv", "node_modules"})
    """Installed, never committed: no repair session can put a program there for good."""

    @staticmethod
    def is_inside(program: str, directory: str) -> bool:
        if "/" not in program:
            return False
        root = posixpath.normpath(directory)
        resolved = posixpath.normpath(posixpath.join(root, program))
        return resolved.startswith(root.rstrip("/") + "/")

    @staticmethod
    def made_by_the_work(program: str, checkout: str, cwd: str | None = None) -> bool:
        if "/" not in program:
            return False
        resolved = posixpath.join(checkout if cwd is None else cwd, program)
        if not GateProgram.is_inside(resolved, checkout):
            return False
        parts = posixpath.normpath(program).split("/")
        return GateProgram.ENVIRONMENT_DIRECTORIES.isdisjoint(parts)
