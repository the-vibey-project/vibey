# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The three git questions the gutted-file guard asks, each a fixed argv."""

from __future__ import annotations

import subprocess  # nosec B404
from pathlib import Path

from vibey.infrastructure.qwenloop.services.interfaces.git_worktree_interface import (
    GitWorktreeInterface,
)


class GitWorktree(GitWorktreeInterface):
    """Every call is an argv list run inside the worktree, with `git` found on PATH."""

    def changed_line_counts(self, worktree: Path) -> tuple[tuple[str, int, int], ...]:
        # -z so a path with a space or a non-ASCII character is not quoted, and no rename
        # detection so each record is one path.
        output = self._run(worktree, ["diff", "--numstat", "-z", "--no-renames"], check=True)
        rows: list[tuple[str, int, int]] = []
        for record in output.stdout.split("\0"):
            if not record:
                continue
            added, deleted, path = record.split("\t", 2)
            if added == "-":  # a binary file has no line counts
                continue
            rows.append((path, int(added), int(deleted)))
        return tuple(rows)

    def head_line_count(self, worktree: Path, path: str) -> int:
        shown = self._run(worktree, ["show", f"HEAD:{path}"], check=False)
        return shown.stdout.count("\n") if shown.returncode == 0 else 0

    def restore(self, worktree: Path, path: str) -> None:
        self._run(worktree, ["checkout", "--", path], check=True)

    def _run(
        self, worktree: Path, args: list[str], *, check: bool
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # nosec B603 B607 - fixed argv, git on PATH
            ["git", *args],
            cwd=worktree,
            capture_output=True,
            text=True,
            errors="replace",
            check=check,
        )
