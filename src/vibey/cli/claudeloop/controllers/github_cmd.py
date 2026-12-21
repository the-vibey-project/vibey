# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.github_cmd_interface import GithubCmdInterface


class GithubCmd(GithubCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.github_cmd`."""

    app = typer.Typer(help="GitHub repo and issue resources for the active run")

    @staticmethod
    @app.command("add")
    def add(
        repo_ref: str = typer.Argument(..., help="OWNER/REPO or OWNER/REPO@REF"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="github",
                value=repo_ref,
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued github add for run {result.run_id}: {repo_ref}")

    @staticmethod
    @app.command("import-issue")
    def import_issue(
        issue_ref: str = typer.Argument(..., help="OWNER/REPO#N"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="issue",
                value=issue_ref,
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued github import-issue for run {result.run_id}: {issue_ref}")
