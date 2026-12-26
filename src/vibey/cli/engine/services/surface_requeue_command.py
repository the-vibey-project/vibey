# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.surface_requeue_command_interface import (
    SurfaceRequeueCommandInterface,
)
from vibey.domain.engine.models.requeue_refused import RequeueRefused
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)


class SurfaceRequeueCommand(SurfaceRequeueCommandInterface):
    """A thin command: `SurfaceRequeuer` decides what can be granted, and says why not."""

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        environ: Mapping[str, str] = os.environ,
    ) -> None:
        self._open_app = open_app
        self._environ = environ

    async def run(self, dead_letter_id: UUID, *, answered_by: str | None) -> int:
        who = answered_by or self._environ.get("USER") or "operator"
        async with self._open_app() as resources:
            composition = CliComposition.current().compose_surfaces()
            try:
                result = await composition.requeuer(resources).requeue(
                    dead_letter_id, answered_by=who
                )
            except (RequeueRefused, SurfaceTransportNotConfigured) as exc:
                typer.echo(str(exc), err=True)
                return 1
            finally:
                await composition.aclose()
        typer.echo(
            f"granted {result.surface}.{result.operation} (op {result.op_id}) "
            f"as request {result.request_id}"
        )
        return 0
