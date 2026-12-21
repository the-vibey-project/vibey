# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.application.codexloop.services.list_threads import ListThreads
from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.threads_interface import ThreadsInterface
from vibey.cli.codexloop.services.render_support import RenderSupport


class Threads(ThreadsInterface):
    """``codexloop threads`` — this product's run registry, not vendor sessions."""

    @staticmethod
    def threads() -> None:
        """List this product's run registry (not vendor Codex sessions)."""
        ctx = Bootstrap.build_runner(ensure_run=False)
        typer.echo(RenderSupport.render_threads(ListThreads.list_threads(ctx)))
