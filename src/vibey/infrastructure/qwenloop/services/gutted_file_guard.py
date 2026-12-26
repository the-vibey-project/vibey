# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Puts back tracked files that one storm attempt gutted."""

from __future__ import annotations

from pathlib import Path

from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.infrastructure.qwenloop.services.git_worktree import GitWorktree
from vibey.infrastructure.qwenloop.services.interfaces.git_worktree_interface import (
    GitWorktreeInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.gutted_file_guard_interface import (
    GuttedFileGuardInterface,
)


class GuttedFileGuard(GuttedFileGuardInterface):
    """A tracked file is gutted when it had at least `min_lines` lines at HEAD and its net
    lost lines exceed `loss_fraction` of them. A whole-file rewrite that drops most of a file
    is what a small model does when it cannot reproduce the file, so the file is restored."""

    def __init__(
        self,
        *,
        git: GitWorktreeInterface | None = None,
        min_lines: int = 40,
        loss_fraction: float = 0.5,
    ) -> None:
        if min_lines < 1:
            raise ValueError("storm_gutted_min_lines must be at least 1")
        if not 0 < loss_fraction < 1:
            raise ValueError("storm_gutted_loss_fraction must be between 0 and 1")
        self._git = git or GitWorktree()
        self._min_lines = min_lines
        self._loss_fraction = loss_fraction

    @classmethod
    def from_config(
        cls, config: QwenConfig, *, git: GitWorktreeInterface | None = None
    ) -> GuttedFileGuard:
        return cls(
            git=git,
            min_lines=config.storm_gutted_min_lines,
            loss_fraction=config.storm_gutted_loss_fraction,
        )

    def restore_gutted(self, worktree: Path) -> tuple[str, ...]:
        restored: list[str] = []
        for path, added, deleted in self._git.changed_line_counts(worktree):
            before = self._git.head_line_count(worktree, path)
            if before >= self._min_lines and deleted - added > int(before * self._loss_fraction):
                self._git.restore(worktree, path)
                restored.append(path)
        return tuple(restored)
