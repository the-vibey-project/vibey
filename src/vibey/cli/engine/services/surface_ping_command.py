# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
from collections.abc import Callable, Mapping

import typer

from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
    SurfaceCompositionInterface,
)
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.cli_composition_interface import (
    CliCompositionInterface,
)
from vibey.cli.engine.services.interfaces.surface_ping_command_interface import (
    SurfacePingCommandInterface,
)
from vibey.cli.engine.services.interfaces.surface_presenter_interface import (
    SurfacePresenterInterface,
)
from vibey.cli.engine.services.surface_presenter import SurfacePresenter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.vibey_error import VibeyError


class SurfacePingCommand(SurfacePingCommandInterface):
    """Asks each lane over the bus, so it needs no database."""

    def __init__(
        self,
        *,
        presenter: SurfacePresenterInterface | None = None,
        current: Callable[[], CliCompositionInterface] = CliComposition.current,
    ) -> None:
        self._current = current
        self._presenter = SurfacePresenter() if presenter is None else presenter

    async def run(self, names: tuple[SurfaceName, ...], *, as_json: bool) -> int:
        composition = self._current().compose_surfaces()
        try:
            # Together, so several lanes that are down cost one timeout and not one each.
            results = await asyncio.gather(*(self._ask(composition, name) for name in names))
        finally:
            await composition.aclose()
        if as_json:
            typer.echo(self._presenter.ping_json(results))
        else:
            for surface, answer, error in results:
                typer.echo(self._presenter.ping_line(surface, answer, error))
        return 0 if all(error is None for _, _, error in results) else 1

    async def _ask(
        self, composition: SurfaceCompositionInterface, name: SurfaceName
    ) -> tuple[str, Mapping[str, object] | None, str | None]:
        try:
            return name.value, await composition.lane_client().ping(name), None
        except (VibeyError, ValueError) as exc:  # ValueError: an AMQP URL nothing can use
            return name.value, None, str(exc)
