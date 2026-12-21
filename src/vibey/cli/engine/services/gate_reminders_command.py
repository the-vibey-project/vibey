# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.gate_reminders_command_interface import (
    GateRemindersCommandInterface,
)
from vibey.cli.engine.services.interfaces.gate_reminders_presenter_interface import (
    GateRemindersPresenterInterface,
)


class GateRemindersCommand(GateRemindersCommandInterface):
    """Runs one reminder sweep -- every project's, or one project's -- and prints it."""

    def __init__(
        self,
        *,
        presenter: GateRemindersPresenterInterface | None = None,
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport

        if presenter is None:
            presenter = GateNoticesSupport.gate_reminders_presenter()
        self._presenter = presenter
        self._open_app = open_app

    async def run(self, project_id: UUID | None, *, as_json: bool, dry_run: bool) -> None:
        async with self._open_app() as resources:
            if project_id is not None and await resources.projects.get(project_id) is None:
                # stderr, so a `--json` reader's stdout is never anything but JSON.
                typer.echo(f"unknown project {project_id}", err=True)
                raise typer.Exit(1)
            report = await resources.gate_reminder.run(project_id, dry_run=dry_run)
        if as_json:
            typer.echo(self._presenter.json(report))
        else:
            typer.echo("\n".join(self._presenter.lines(report)))
        if not report.ok:
            raise typer.Exit(1)
