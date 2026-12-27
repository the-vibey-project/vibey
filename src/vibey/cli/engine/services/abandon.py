# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.abandon_presenter import AbandonPresenter
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.abandon_interface import AbandonInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.abandon_command import AbandonCommand


class Abandon(AbandonInterface):
    """`vibey abandon PROJECT_ID --reason TEXT`: the operator's clean exit for a project that
    is not going to finish.

    The project moves into abandoned through the phase machine's own guard, every job of it
    that could still run is cancelled, and every gate it is waiting on is withdrawn -- in one
    transaction, recorded on its ledger as a `PhaseTransitioned` carrying the reason, who
    abandoned it and what it stopped, and one `GateWithdrawn` per gate. Nothing is deleted.
    Abandoning a project already abandoned changes nothing and says so; a done project is
    refused, since it finished. `--dry-run` lists what would be cancelled and withdrawn and
    writes nothing.

    The human reading is one short block; `--json` is the same report for a program -- a
    fixed contract (doctrine 7).
    """

    @classmethod
    @functools.cache
    def abandon_presenter(cls) -> AbandonPresenter:
        return AbandonPresenter()

    @classmethod
    @functools.cache
    def abandon_instance(cls) -> AbandonCommand:
        from vibey.cli.engine.services.abandon_command import AbandonCommand

        return AbandonCommand()

    """The command `vibey abandon` runs. Annotated with the interface so `mypy --strict`
checks the class against its declared seam."""

    @staticmethod
    def abandon(
        project_id: Annotated[UUID, typer.Argument(help="The project to abandon.")],
        reason: Annotated[
            str,
            typer.Option(
                "--reason",
                help="Why the project is being abandoned. Recorded on its ledger with the move.",
            ),
        ],
        by: Annotated[
            str | None,
            typer.Option(
                "--by",
                help="The name this abandonment is recorded under, for a tool that runs the "
                "command. Defaults to the account running it. A label for the record, not a "
                "permission: the account is recorded beside it.",
            ),
        ] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print JSON instead (project_id, name, from, to, cycle, dry_run, "
                "already_abandoned, written, reason, by, account, cancelled_jobs, "
                "withdrawn_gates).",
            ),
        ] = False,
        dry_run: Annotated[
            bool,
            typer.Option(
                "--dry-run", help="List what would be cancelled and withdrawn; write nothing."
            ),
        ] = False,
    ) -> None:
        """Abandon a project that is not going to finish: its jobs are cancelled, its gates
        withdrawn, and the move is recorded on its ledger with the reason.

        A project already abandoned is left as it is (exit 0); a done project is refused.
        """
        with Errors.guard():
            asyncio.run(
                Abandon.abandon_instance().run(
                    project_id, reason=reason, by=by, as_json=as_json, dry_run=dry_run
                )
            )
