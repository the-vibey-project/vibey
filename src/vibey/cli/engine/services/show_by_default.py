# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import ClassVar

import typer
from typer.core import TyperGroup

from vibey.cli.engine.services.interfaces.show_by_default_interface import ShowByDefaultInterface


class ShowByDefault(TyperGroup, ShowByDefaultInterface):
    """`vibey budget` with no subcommand shows a budget.

    A group reads its own arguments before its subcommand's name, so an optional
    PROJECT_ID on the group itself would swallow `set` and `clear`. So the group takes
    none: anything that is not a subcommand's name or `--help` -- a project id, `--json`,
    `--all`, or nothing at all -- is handed to `show`.
    """

    DEFAULT: ClassVar[str] = "show"

    # The base names the context of the click typer vendors privately (`typer._click`);
    # `typer.Context`, the public name, is the context typer hands every command.
    def parse_args(self, ctx: typer.Context, args: list[str]) -> list[str]:  # type: ignore[override]
        if not args or (args[0] not in self.commands and args[0] not in ctx.help_option_names):
            args = [self.DEFAULT, *args]
        return super().parse_args(ctx, args)
