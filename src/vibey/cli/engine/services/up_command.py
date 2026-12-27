# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey up`: one command that brings up what runs vibey on this computer.

In order, stopping at the first step that cannot be done:

1. **The database is reachable.** The DSN is `VIBEY_PG_URL` and nothing else; unset is a
   refusal, never a guessed localhost database (`bootstrap.database_url`). Unreachable is
   reported with the reason. With `--install-postgres` it first runs the same local install
   `vibey install --postgres` does (Homebrew, apt or dnf; it starts the service) and checks
   again. Nothing here creates roles or applies migrations: that is `vibey migrate`, which
   needs the owner's DSN, and `vibey doctor` says when it is owed.
2. **The loop services run**, only when engines are invoked as a service (`loop_up_step.py`,
   vibey#1029); silent otherwise, and skipped with `--no-loops`.
3. **The hub runs.** `vibey hub start`'s own logic, so a hub that already runs is left alone
   and a second is never launched.
4. **One worker serves every project.** `vibey worker --all-projects`, detached, its output
   appended to `$XDG_STATE_HOME/vibey/worker.log`. A worker that already serves every project
   is left alone; a worker scoped to one project does not count, since it would leave the
   others unserved. Everything after `--` is passed to the worker.

`--dry-run` only reads (it still opens one database connection) and says what each step would
do. `--no-hub`, `--no-loops` and `--no-worker` skip a step. There is no `vibey down`: `vibey hub
stop` and `vibey recover --stop-workers` stop what they started, as they stop what anything
else did; a loop service is stopped by signalling its pid (SIGTERM drains it).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

import typer

from vibey.cli.engine.services.interfaces.hub_engine_command_interface import (
    HubEngineCommandInterface,
)
from vibey.cli.engine.services.interfaces.loop_up_step_interface import LoopUpStepInterface
from vibey.cli.engine.services.interfaces.up_command_interface import UpCommandInterface
from vibey.infrastructure.engine.services.interfaces.database_reachability_interface import (
    DatabaseReachabilityInterface,
)
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)
from vibey.infrastructure.engine.services.interfaces.worker_launcher_interface import (
    WorkerLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
    WorkerStopperInterface,
)
from vibey.infrastructure.engine.services.worker_processes import WorkerProcesses


class UpCommand(UpCommandInterface):
    """Checks the database, then starts the hub and the shared worker if they are not up."""

    EXIT_FAILED: Final = 1

    PROBE_SECONDS: Final = 5.0

    """How long one connection attempt to the database may take."""

    def __init__(
        self,
        *,
        database_url: Callable[[], str],
        probe: DatabaseReachabilityInterface,
        postgres: PostgresLocalServiceInterface,
        hub: HubEngineCommandInterface,
        stopper: WorkerStopperInterface,
        launcher: WorkerLauncherInterface,
        default_log: Callable[[], Path],
        loop_step: LoopUpStepInterface,
    ) -> None:
        self._database_url = database_url
        self._probe = probe
        self._postgres = postgres
        self._hub = hub
        self._stopper = stopper
        self._launcher = launcher
        self._default_log = default_log
        self._loop_step = loop_step

    def run(
        self,
        *,
        timeout: float,
        install_postgres: bool,
        hub: bool,
        worker: bool,
        loops: bool,
        worker_args: Sequence[str],
        log: Path | None,
        dry_run: bool,
    ) -> None:
        self._database(install_postgres=install_postgres, dry_run=dry_run)
        self._loop_step.run(timeout=timeout, enabled=loops, dry_run=dry_run)
        self._hub_step(timeout=timeout, enabled=hub, dry_run=dry_run)
        self._worker_step(
            enabled=worker, worker_args=worker_args, log=log or self._default_log(), dry_run=dry_run
        )
        typer.echo("check the whole install with: vibey doctor")

    def _database(self, *, install_postgres: bool, dry_run: bool) -> None:
        dsn = self._database_url()  # unset raises: vibey does not guess a database
        reason = self._probe.check(dsn, timeout=UpCommand.PROBE_SECONDS)
        if reason is not None and dry_run:
            if install_postgres:
                typer.echo(f"database: not reachable ({reason}); would install PostgreSQL")
            else:
                typer.echo(f"database: not reachable ({reason})")
            return
        if reason is not None and install_postgres:
            installed = self._postgres.install()
            if not installed.ok:
                self._refuse(f"could not bring PostgreSQL up: {installed.detail}")
            reason = self._probe.check(dsn, timeout=UpCommand.PROBE_SECONDS)
        if reason is not None:
            hint = "" if install_postgres else "; `vibey up --install-postgres` installs one"
            self._refuse(f"the database is not reachable: {reason}{hint}")
        typer.echo("database: reachable")

    def _hub_step(self, *, timeout: float, enabled: bool, dry_run: bool) -> None:
        if not enabled:
            typer.echo("hub: skipped (--no-hub)")
        elif dry_run:
            typer.echo("would start the hub (vibey hub start), unless one runs")
        else:
            self._hub.start(timeout)

    def _worker_step(
        self, *, enabled: bool, worker_args: Sequence[str], log: Path, dry_run: bool
    ) -> None:
        if not enabled:
            typer.echo("worker: skipped (--no-worker)")
            return
        running = [
            row
            for row in self._stopper.plan(include_shared=True).workers
            if WorkerProcesses.worker_scope(row.argv) == WorkerProcesses.SHARED
        ]
        if running:
            typer.echo(f"worker already running (pid {running[0].pid})")
            return
        arguments = ["worker", "--all-projects", *worker_args]
        if dry_run:
            typer.echo(f"would start: vibey {' '.join(arguments)} (log {log})")
            return
        pid = self._launcher.start(arguments, log=log)
        typer.echo(f"worker started (pid {pid}); log: {log}")

    @staticmethod
    def _refuse(message: str) -> None:
        typer.echo(message, err=True)
        raise typer.Exit(UpCommand.EXIT_FAILED)
