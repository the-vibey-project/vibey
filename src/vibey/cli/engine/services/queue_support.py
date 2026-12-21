# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.queue_support_interface import QueueSupportInterface
from vibey.cli.engine.services.queue_presenter import QueuePresenter

if TYPE_CHECKING:
    from vibey.cli.engine.services.queue_command import QueueCommand


class QueueSupport(QueueSupportInterface):
    """`vibey queue`: see the queue in claim order, and move a job to the front (ADR-0054).

    `bump` puts a job next in line -- after whatever is running, which is never interrupted
    -- behind every job bumped before it and ahead of everything else, and pulls its
    unfinished dependencies forward with it. `unbump` takes it out of the named set; the lane
    is re-derived, so nothing it pulled in is left behind unless another named job needs it.
    `list` shows what will run, in the order it will run. `reap` runs the queue reaper once,
    on demand -- the same pass the worker runs when idle (ADR-0056) -- and `--dry-run` judges
    everything and changes nothing.

    Who may reorder is decided by the project's own reviewed configuration, never by
    anything on this command line: the operator is the account that owns
    `<repo>/vibey.toml`, and `--source NAME` is honoured only for a name that file declares,
    run by that same account. Anyone else is refused, the refusal is recorded, and the
    command exits 3 with the reason (12.j). Every request is recorded on the ledger.
    The human reading comes first; `--json` is the same result for a program (doctrine 7).
    """

    @classmethod
    @functools.cache
    def queue_presenter(cls) -> QueuePresenter:
        return QueuePresenter()

    @classmethod
    @functools.cache
    def queue_instance(cls) -> QueueCommand:
        from vibey.cli.engine.services.queue_command import QueueCommand

        return QueueCommand()

    """The command `vibey queue` runs. Annotated with the interface so `mypy --strict`
checks the class against its declared seam."""

    queue_app = typer.Typer(name="queue", invoke_without_command=True)

    ProjectOption = Annotated[
        UUID | None,
        typer.Option(
            "--project",
            help="The project whose queue this is; defaults to the latest. The grant is read "
            "from this project's own vibey.toml, and the request is recorded on its ledger.",
        ),
    ]

    SourceOption = Annotated[
        str | None,
        typer.Option(
            "--source",
            help="An automation naming itself. Omitted, the caller must be the operator: the "
            "account that owns the project's vibey.toml. Given, the name must be declared in "
            "that file's `[queue.priority] sources` and the caller must still be that account. "
            "Anything else is refused and the refusal recorded.",
        ),
    ]

    JsonOption = Annotated[bool, typer.Option("--json", help="Print JSON instead of lines.")]

    @staticmethod
    @queue_app.callback(invoke_without_command=True)
    def queue(ctx: typer.Context) -> None:
        """See the job queue in claim order, and move a job to the front of it."""
        # Module-level functions from here down because typer builds a command from a
        # plain function's signature. They hold no logic; the command class does.
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @queue_app.command("bump")
    def queue_bump(
        job_id: Annotated[UUID, typer.Argument(help="The job to run next.")],
        project_id: QueueSupport.ProjectOption = None,
        source: QueueSupport.SourceOption = None,
        as_json: QueueSupport.JsonOption = False,
    ) -> None:
        """Run a job next: after whatever is running, ahead of all un-bumped work, behind
        anything bumped before it. Its unfinished dependencies move forward with it."""
        with Errors.guard():
            asyncio.run(
                QueueSupport.queue_instance().bump(
                    job_id, project_id=project_id, source=source, as_json=as_json
                )
            )

    @staticmethod
    @queue_app.command("unbump")
    def queue_unbump(
        job_id: Annotated[UUID, typer.Argument(help="The job to return to normal order.")],
        project_id: QueueSupport.ProjectOption = None,
        source: QueueSupport.SourceOption = None,
        as_json: QueueSupport.JsonOption = False,
    ) -> None:
        """Take a job out of the lane, with every pulled-in dependency no remaining named job
        needs. Refused while another named job depends on this one."""
        with Errors.guard():
            asyncio.run(
                QueueSupport.queue_instance().unbump(
                    job_id, project_id=project_id, source=source, as_json=as_json
                )
            )

    @staticmethod
    @queue_app.command("list")
    def queue_list(
        project_id: Annotated[
            UUID | None, typer.Argument(help="Project whose queue to show; defaults to the latest.")
        ] = None,
        as_json: QueueSupport.JsonOption = False,
    ) -> None:
        """Show every unfinished job: running work first, then waiting work in claim order."""
        with Errors.guard():
            asyncio.run(QueueSupport.queue_instance().list(project_id, as_json=as_json))

    @staticmethod
    @queue_app.command("reap")
    def queue_reap(
        project_id: QueueSupport.ProjectOption = None,
        dry_run: Annotated[
            bool,
            typer.Option(
                "--dry-run",
                help="Judge every lease, queue and dead letter and change nothing: no requeue, "
                "no park, no ledger event, no broker policy write.",
            ),
        ] = False,
        as_json: QueueSupport.JsonOption = False,
    ) -> None:
        """Reap stuck work once: expired leases, ready work nobody takes, and -- with a broker
        configured -- its queues and dead letters. Exits 1 if a source could not be read."""
        with Errors.guard():
            asyncio.run(
                QueueSupport.queue_instance().reap(project_id, dry_run=dry_run, as_json=as_json)
            )
