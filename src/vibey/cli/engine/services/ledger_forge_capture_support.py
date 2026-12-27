# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from typing import Annotated

import typer

from vibey.cli.engine.services.interfaces.ledger_forge_capture_support_interface import (
    LedgerForgeCaptureSupportInterface,
)


class LedgerForgeCaptureSupport(LedgerForgeCaptureSupportInterface):
    """`vibey ledger forge-capture`: the forge's state as append-only ledger records (#136)."""

    @staticmethod
    def ledger_forge_capture(
        forge: Annotated[
            str, typer.Option("--forge", help="github, forgejo, gitlab or bitbucket.")
        ] = "github",
        repo: Annotated[
            str | None,
            typer.Option("--repo", help="owner/name; defaults to the configured repository."),
        ] = None,
        classes: Annotated[
            str | None,
            typer.Option("--classes", help="Comma-separated artifact classes; default all."),
        ] = None,
        since: Annotated[
            str | None,
            typer.Option("--since", help="ISO-8601 time, or `resume` for the last capture's."),
        ] = None,
        per_page: Annotated[int, typer.Option("--per-page", min=1, max=100)] = 100,
        clock_skew: Annotated[
            float, typer.Option("--clock-skew", min=0, help="Seconds re-read before a resume.")
        ] = 300.0,
        as_json: Annotated[bool, typer.Option("--json", help="Print the manifest.")] = False,
    ) -> None:
        """Capture the forge's state into the ledger; read-only against the forge."""
        # Imported here: the command pulls in the forge adapters, which no other command needs.
        from vibey.cli.engine.services.ledger_forge_capture_command import (
            LedgerForgeCaptureCommand,
        )

        asyncio.run(
            LedgerForgeCaptureCommand().run(
                forge=forge,
                repository=repo,
                classes=None
                if classes is None
                else [name.strip() for name in classes.split(",") if name.strip()],
                since=since,
                per_page=per_page,
                clock_skew=clock_skew,
                as_json=as_json,
            )
        )
