# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.skills_context_result import SkillsContextResult


@runtime_checkable
class SkillsContextCompilerInterface(Protocol):
    async def compile(self, *, job: object, worktree_path: Path) -> SkillsContextResult: ...
