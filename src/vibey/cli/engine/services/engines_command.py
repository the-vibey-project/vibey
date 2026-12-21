# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.engines_command_interface import EnginesCommandInterface
from vibey.cli.engine.services.interfaces.engines_presenter_interface import (
    EnginesPresenterInterface,
)
from vibey.cli.engine.services.interfaces.project_target_interface import ProjectTargetInterface
from vibey.cli.engine.services.project_target import ProjectTarget
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)


class EnginesCommand(EnginesCommandInterface):
    """Finds the project, reads its engine health rows, prints them."""

    def __init__(
        self,
        *,
        presenter: EnginesPresenterInterface | None = None,
        target: ProjectTargetInterface = ProjectTarget.project_target(),
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.engines import Engines

        if presenter is None:
            presenter = Engines.engines_presenter()
        self._presenter = presenter
        self._target = target
        self._open_app = open_app

    async def run(self, project_id: UUID | None, *, as_json: bool) -> None:
        async with self._open_app() as resources:
            if project_id is None:
                project_id = (await self._target.latest(resources, as_json=as_json)).project_id
            health = PostgresEngineHealthRepository(resources.ledger._pool)
            records = await health.list_for_project(project_id)
        if as_json:
            typer.echo(self._presenter.engines_json(project_id, records))
        elif not records:
            typer.echo("no engines recorded for project")
        else:
            typer.echo("\n".join(self._presenter.table(records)))
