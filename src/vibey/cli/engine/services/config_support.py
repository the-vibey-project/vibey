# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey config`: an existing project's stored settings."""

import asyncio
from typing import Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.config_command import ConfigCommand
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.config_support_interface import ConfigSupportInterface


class ConfigSupport(ConfigSupportInterface):
    config_app = typer.Typer(
        name="config", help="An existing project's stored settings.", no_args_is_help=True
    )

    @classmethod
    def config_command(cls) -> ConfigCommand:
        return ConfigCommand()

    @staticmethod
    @config_app.command("refresh")
    def config_refresh(
        project_id: Annotated[UUID, typer.Argument(help="The project to refresh.")],
        table: Annotated[
            list[str] | None,
            typer.Option("--table", help="A table to re-read; repeatable. Default: gates."),
        ] = None,
        replan: Annotated[
            bool,
            typer.Option("--replan", help="Also cancel this BUILD cycle and plan it again."),
        ] = False,
        reason: Annotated[
            str, typer.Option("--reason", help="Why; required with --replan --yes.")
        ] = "",
        by: Annotated[
            str | None, typer.Option("--by", help="The name the change is recorded under.")
        ] = None,
        yes: Annotated[bool, typer.Option("--yes", help="Apply; without it, only show.")] = False,
        as_json: Annotated[bool, typer.Option("--json", help="Print JSON instead.")] = False,
    ) -> None:
        """Re-read a project's vibey.toml into its stored settings."""
        with Errors.guard():
            asyncio.run(
                ConfigSupport.config_command().refresh(
                    project_id,
                    tables=tuple(table or ()),
                    replan=replan,
                    reason=reason,
                    by=by,
                    yes=yes,
                    as_json=as_json,
                )
            )
