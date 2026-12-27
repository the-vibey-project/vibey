# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import signal
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.cli.engine.services.interfaces.surface_serve_command_interface import (
    SurfaceServeCommandInterface,
)
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue


class SurfaceServeCommand(SurfaceServeCommandInterface):
    """The lane process (ADR-0047 §12): one lane, or all of them on one machine."""

    def __init__(
        self,
        *,
        catalogue: SurfaceCatalogueInterface | None = None,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        latch: SigtermLatchInterface | None = None,
    ) -> None:
        self._catalogue = SurfaceCatalogue() if catalogue is None else catalogue
        self._open_app = open_app
        self._latch = SigtermLatch.sigterm_latch() if latch is None else latch

    def names(self, name: str | None, all_: bool) -> tuple[SurfaceName, ...]:
        if (name is None) != all_:
            raise typer.BadParameter("give exactly one of a surface's name or --all")
        if name is None:
            return self._catalogue.surfaces()
        try:
            return (self._catalogue.parse_surface(name),)
        except ValueError as exc:
            raise typer.BadParameter(str(exc), param_hint="NAME") from exc

    async def run(self, names: tuple[SurfaceName, ...], stop: asyncio.Event) -> int:
        loop = asyncio.get_running_loop()
        for signum in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(signum, stop.set)
        # A SIGTERM that arrived while the process was starting was only remembered.
        self._latch.release()
        if self._latch.fired:
            stop.set()
        async with self._open_app() as resources:
            composition = CliComposition.current().compose_surfaces()
            try:
                hosts = [composition.host(name, resources) for name in names]
                lanes = [asyncio.ensure_future(host.run(stop)) for host in hosts]
                # A lane returns early only when it lost its lease: stop the rest, so the
                # supervisor restarts the whole process rather than leaving one lane out.
                await asyncio.wait(lanes, return_when=asyncio.FIRST_COMPLETED)
                stop.set()
                await asyncio.wait(lanes)
                return max(lane.result() for lane in lanes)
            finally:
                await composition.aclose()
