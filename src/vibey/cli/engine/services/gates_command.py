# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.gates_command_interface import GatesCommandInterface
from vibey.cli.engine.services.interfaces.gates_presenter_interface import GatesPresenterInterface


class GatesCommand(GatesCommandInterface):
    """Reads the open gates -- every project's, or one project's -- and prints them."""

    def __init__(
        self,
        *,
        presenter: GatesPresenterInterface | None = None,
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.gates import Gates

        if presenter is None:
            presenter = Gates.gates_presenter()
        self._presenter = presenter
        self._open_app = open_app

    async def run(self, project_id: UUID | None, *, as_json: bool) -> None:
        scope: str | None = None
        projects: Sequence[ProjectRecord]
        async with self._open_app() as resources:
            if project_id is None:
                # Gates first: a gate never outlives its project (ON DELETE CASCADE), so
                # every project a gate read here names is still there to be read next.
                gates = await resources.gates.open_all()
                projects = await resources.projects.list_all()
            else:
                project = await resources.projects.get(project_id)
                if project is None:
                    # stderr, so a `--json` reader's stdout is never anything but JSON.
                    typer.echo(f"unknown project {project_id}", err=True)
                    raise typer.Exit(1)
                scope = project.name
                gates = await resources.gates.open_for_project(project_id)
                projects = (project,)
        names = {project.project_id: project.name for project in projects}
        # A gate whose project was deleted between the two reads went with it: it is no
        # longer waiting on anyone, so it is not listed.
        listed = tuple(gate for gate in gates if gate.project_id in names)
        if as_json:
            typer.echo(self._presenter.gates_json(listed, names))
        else:
            typer.echo("\n".join(self._presenter.gates(listed, names, scope=scope)))
