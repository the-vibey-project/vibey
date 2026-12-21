# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ListThreads` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.models.runner_context import RunnerContext
    from vibey.domain.codexloop.models.thread_ref import ThreadRef


@runtime_checkable
class ListThreadsInterface(Protocol):
    @staticmethod
    def list_threads(ctx: RunnerContext) -> Sequence[ThreadRef]: ...
