# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.queue_command_interface import QueueCommandInterface
from vibey.cli.engine.services.interfaces.queue_presenter_interface import QueuePresenterInterface
from vibey.domain.engine.models.priority_change import (
    PriorityChange,
)


class QueueCommand(QueueCommandInterface):
    """Opens the app, asks the one priority service to move or list, prints."""

    def __init__(
        self,
        *,
        presenter: QueuePresenterInterface | None = None,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] | None = None,
    ) -> None:
        from vibey.cli.engine.services.queue_support import QueueSupport

        if presenter is None:
            presenter = QueueSupport.queue_presenter()
        self._presenter = presenter
        self._open_app = open_app or CliComposition.composed
        self._open_reader = open_app or CliComposition.reading

    async def bump(
        self, job_id: UUID, *, project_id: UUID | None, source: str | None, as_json: bool
    ) -> None:
        async with self._open_app() as resources:
            project = await self._project(resources, project_id)
            change = await resources.queue_priority.bump(project, job_id, source=source)
        self._print_change(change, as_json=as_json)

    async def unbump(
        self, job_id: UUID, *, project_id: UUID | None, source: str | None, as_json: bool
    ) -> None:
        async with self._open_app() as resources:
            project = await self._project(resources, project_id)
            change = await resources.queue_priority.unbump(project, job_id, source=source)
        self._print_change(change, as_json=as_json)

    async def list(self, project_id: UUID | None, *, as_json: bool) -> None:
        async with self._open_reader() as resources:
            target = await self._project(resources, project_id)
            entries = await resources.queue_priority.queue(target)
        if as_json:
            typer.echo(self._presenter.entries_json(target, entries))
        else:
            typer.echo("\n".join(self._presenter.entries(entries)))

    async def reap(self, project_id: UUID | None, *, dry_run: bool, as_json: bool) -> None:
        """Exits 1 when the pass could not read a source or verify the broker policy: a
        reaper never reports success it did not observe (12.e)."""
        async with self._open_app() as resources:
            target = await self._project(resources, project_id)
            report = await resources.queue_reaper.run(target, dry_run=dry_run)
        if as_json:
            typer.echo(self._presenter.reap_json(report))
        else:
            typer.echo("\n".join(self._presenter.reap(report)))
        if not report.ok:
            raise typer.Exit(1)

    def _print_change(self, change: PriorityChange, *, as_json: bool) -> None:
        if as_json:
            typer.echo(self._presenter.change_json(change))
        else:
            typer.echo("\n".join(self._presenter.change(change)))

    @staticmethod
    async def _project(resources: AppResources, project_id: UUID | None) -> UUID:
        if project_id is None:
            latest = await resources.projects.get_latest()
            if latest is None:
                typer.echo("no projects found; create one with `vibey new` first")
                raise typer.Exit(1)
            return latest.project_id
        if await resources.projects.get(project_id) is None:
            typer.echo(f"unknown project {project_id}")
            raise typer.Exit(1)
        return project_id
