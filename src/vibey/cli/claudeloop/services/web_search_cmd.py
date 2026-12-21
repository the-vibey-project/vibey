# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.web_search_cmd_interface import WebSearchCmdInterface


class WebSearchCmd(WebSearchCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.web_search_cmd`."""

    @staticmethod
    def web_search_cmd(
        query: str = typer.Argument(..., help="Web search query"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Enable web search and inject the query as an immediate prompt."""
        cwd = Path.cwd()
        try:
            BootstrapOps.enqueue_resource(
                cwd,
                action="add",
                kind="web-search",
                value=query,
                run_id=run_id,
            )
            result = BootstrapOps.enqueue_prompt(cwd, query, immediate=True, run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued web-search + prompt_now for run {result.run_id}")
