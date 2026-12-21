# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.skill_cmd_interface import SkillCmdInterface


class SkillCmd(SkillCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.skill_cmd`."""

    app = typer.Typer(help="Add or remove skills for the active run")

    @staticmethod
    @app.command("add")
    def add(
        name: str = typer.Argument(..., help="Skill name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(), action="add", kind="skill", value=name, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued skill add for run {result.run_id}: {name}")

    @staticmethod
    @app.command("rm")
    def rm(
        name: str = typer.Argument(..., help="Skill name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(), action="rm", kind="skill", value=name, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued skill rm for run {result.run_id}: {name}")
