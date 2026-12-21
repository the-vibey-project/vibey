# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import Counter
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.projects_command_interface import ProjectsCommandInterface
from vibey.cli.engine.services.interfaces.projects_presenter_interface import (
    ProjectsPresenterInterface,
)


class ProjectsCommand(ProjectsCommandInterface):
    """Reads every project and every open gate, counts the gates per project, prints."""

    def __init__(
        self,
        *,
        presenter: ProjectsPresenterInterface | None = None,
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.projects import Projects

        if presenter is None:
            presenter = Projects.projects_presenter()
        self._presenter = presenter
        self._open_app = open_app

    async def run(self, *, as_json: bool) -> None:
        async with self._open_app() as resources:
            projects = await resources.projects.list_all()
            gates = await resources.gates.open_all()
        open_gates = Counter(gate.project_id for gate in gates)
        if as_json:
            typer.echo(self._presenter.projects_json(projects, open_gates))
        else:
            typer.echo("\n".join(self._presenter.projects(projects, open_gates)))
