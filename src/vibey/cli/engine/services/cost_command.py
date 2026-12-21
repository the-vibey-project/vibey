# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.cost_command_interface import CostCommandInterface
from vibey.cli.engine.services.interfaces.cost_presenter_interface import CostPresenterInterface
from vibey.cli.engine.services.interfaces.project_target_interface import ProjectTargetInterface
from vibey.cli.engine.services.project_target import ProjectTarget
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)


class CostCommand(CostCommandInterface):
    """Finds the project, reads its budget and engine rows, prints them."""

    def __init__(
        self,
        *,
        presenter: CostPresenterInterface | None = None,
        target: ProjectTargetInterface = ProjectTarget.project_target(),
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.cost import Cost

        if presenter is None:
            presenter = Cost.cost_presenter()
        self._presenter = presenter
        self._target = target
        self._open_app = open_app

    async def run(self, project_id: UUID | None, *, as_json: bool) -> None:
        async with self._open_app() as resources:
            if project_id is None:
                project = await self._target.latest(resources, as_json=as_json)
            else:
                project = await self._target.get(resources, project_id, as_json=as_json)
            # The brake's own numbers, not a second opinion (issue #210): the caps through the
            # one parser the worker uses and the spend from the ledger sum the worker checks
            # before every BUILD session, read through the one budget reader `vibey budget`
            # shows.
            budget = await resources.project_budgets.show(project.project_id)
            health = PostgresEngineHealthRepository(resources.ledger._pool)
            records = await health.list_for_project(project.project_id)
        if as_json:
            typer.echo(self._presenter.cost_json(budget, records))
        else:
            typer.echo("\n".join(self._presenter.lines(budget, records)))
