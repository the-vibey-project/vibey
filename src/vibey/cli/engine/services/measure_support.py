# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The typer functions of `vibey measure`; they hold no logic."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.interfaces.measure_support_interface import (
    MeasureSupportInterface,
)
from vibey.cli.engine.services.measure_command import MeasureCommand


class MeasureSupport(MeasureSupportInterface):
    # Static because typer builds a command's options from a plain function's signature.
    # They hold no logic; `MeasureCommand` does.

    @staticmethod
    def measure_show(
        kind: Annotated[str | None, typer.Option("--kind", help="Only this subject kind.")] = None,
        name: Annotated[str | None, typer.Option("--name", help="Only this subject name.")] = None,
        project: Annotated[
            UUID | None,
            typer.Option("--project", help="Also read this project's ledger."),
        ] = None,
        limit: Annotated[
            int, typer.Option("--limit", "-n", min=1, help="At most this many, newest first.")
        ] = 20,
        as_json: Annotated[bool, typer.Option("--json", help="Print one JSON document.")] = False,
    ) -> None:
        """Show recorded measurements, with their object, source, cutoff and state."""
        lines = asyncio.run(
            MeasureCommand().render(
                kind=kind, name=name, project=project, limit=limit, as_json=as_json
            )
        )
        typer.echo("\n".join(lines))

    @staticmethod
    def measure_ingest(
        log: Annotated[
            list[Path] | None,
            typer.Option(
                "--log",
                help="A measurement log to forward; repeat for several. Default: [measure] logs "
                "and the test harness's log.",
            ),
        ] = None,
    ) -> None:
        """Forward measurement logs into the ledger, each record once."""
        code = asyncio.run(
            MeasureCommand().ingest(
                log or [], out=typer.echo, err=lambda line: typer.echo(line, err=True)
            )
        )
        raise typer.Exit(code)
