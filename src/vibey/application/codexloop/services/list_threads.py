# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.interfaces.list_threads_interface import (
    ListThreadsInterface,
)
from vibey.domain.codexloop.models.thread_ref import ThreadRef


class ListThreads(ListThreadsInterface):
    """Use case: list this product's run registry, not vendor sessions."""

    @staticmethod
    def list_threads(ctx: RunnerContext) -> Sequence[ThreadRef]:
        if ctx.catalog is None:
            return ()
        return ctx.catalog.list_threads()
