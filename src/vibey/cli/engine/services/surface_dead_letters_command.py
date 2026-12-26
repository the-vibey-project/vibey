# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.surface_dead_letters_command_interface import (
    SurfaceDeadLettersCommandInterface,
)
from vibey.cli.engine.services.interfaces.surface_presenter_interface import (
    SurfacePresenterInterface,
)
from vibey.cli.engine.services.surface_presenter import SurfacePresenter
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue


class SurfaceDeadLettersCommand(SurfaceDeadLettersCommandInterface):
    """Reads the dead letters from the database, so it works while a lane is down."""

    def __init__(
        self,
        *,
        catalogue: SurfaceCatalogueInterface | None = None,
        presenter: SurfacePresenterInterface | None = None,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
    ) -> None:
        self._catalogue = SurfaceCatalogue() if catalogue is None else catalogue
        self._presenter = SurfacePresenter() if presenter is None else presenter
        self._open_app = open_app

    async def run(
        self, *, surface: str | None, include_answered: bool, limit: int, as_json: bool
    ) -> None:
        wanted = None
        if surface is not None:
            try:
                wanted = self._catalogue.parse_surface(surface).value
            except ValueError as exc:
                raise typer.BadParameter(str(exc), param_hint="--surface") from exc
        async with self._open_app() as resources:
            records = await resources.surface_dead_letters.recent(
                surface=wanted, include_answered=include_answered, limit=limit
            )
        if as_json:
            typer.echo(self._presenter.dead_letters_json(records))
        else:
            typer.echo("\n".join(self._presenter.dead_letters_human(records)))
