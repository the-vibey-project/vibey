# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.qwenloop.services.interfaces.tool_executor_interface import (
    ToolExecutorInterface,
)

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.tool_limits import ToolLimits


@runtime_checkable
class SandboxToolsInterface(ToolExecutorInterface, Protocol):
    """Runs one named tool call inside `worktree` and answers with a JSON-able mapping.

    A failure the model can correct is an `error` entry, never an exception; a path that
    resolves outside `worktree` is refused. An unknown name is answered with the names
    that do exist, so a model that guessed wrong can correct itself on its next turn.
    """

    worktree: Path

    allow_network: bool

    limits: ToolLimits

    #: How long one `shell` command may run before it is killed.
    shell_timeout_seconds: float

    @property
    def tool_names(self) -> tuple[str, ...]:
        """Every tool name `execute` dispatches, in the order the model is told them."""
        ...

    @property
    def answer_chars(self) -> int:
        """The most characters one page of skills_list or skill_read holds, never below the
        skill shelf's `MIN_ANSWER_CHARS`."""
        ...

    @staticmethod
    def answer_budget(answer_tokens: int, max_tool_result_chars: int) -> int:
        """`answer_chars` for `[loops] capability_answer_tokens` and the runner's result cut:
        the smaller of the two, the cut less the page envelope, clamped up to the shelf's
        floor."""
        ...
