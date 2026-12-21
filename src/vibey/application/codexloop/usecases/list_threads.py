# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Use case: list this product's run registry, not vendor sessions."""

from __future__ import annotations

from collections.abc import Sequence

from vibey.application.codexloop.runner import RunnerContext
from vibey.domain.codexloop.session import ThreadRef


def list_threads(ctx: RunnerContext) -> Sequence[ThreadRef]:
    if ctx.catalog is None:
        return ()
    return ctx.catalog.list_threads()
