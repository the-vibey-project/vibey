# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClaudeLoopProcess` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.infrastructure.engine.models.claude_loop_result import ClaudeLoopResult


@runtime_checkable
class ClaudeLoopProcessInterface(Protocol):
    async def run(self, spec: RunSpec, *, web_search: bool = ...) -> ClaudeLoopResult: ...

    def keep_reply(self, worktree: Path, result: ClaudeLoopResult) -> Path: ...
