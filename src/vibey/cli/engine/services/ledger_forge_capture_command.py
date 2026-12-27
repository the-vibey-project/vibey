# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta

import typer

from vibey.application.engine.services.interfaces.forge_record_sink_interface import (
    ForgeRecordSinkInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.ledger_forge_capture_command_interface import (
    LedgerForgeCaptureCommandInterface,
)
from vibey.infrastructure.engine.repositories.ledger_snapshot_store import LedgerSnapshotStore
from vibey.infrastructure.engine.repositories.postgres_forge_record_repository import (
    PostgresForgeRecordRepository,
)
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.forge_inventory_interface import (
    ForgeInventoryInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_selector_interface import (
    ForgeSelectorInterface,
)
from vibey.infrastructure.gh.services.json_forge_inventory import JsonForgeInventory


class LedgerForgeCaptureCommand(LedgerForgeCaptureCommandInterface):
    """Captures the forge's state into the ledger through vibey-gh's snapshot seam.

    The forge is read only. A second run over an unchanged forge appends no record, because
    the store's records are identified by their seal.
    """

    def __init__(
        self,
        *,
        selector: ForgeSelectorInterface | None = None,
        inventory: ForgeInventoryInterface | None = None,
        load_config: Callable[[], GhConfig] = InfrastructureGhConfig.load_config,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        sink: Callable[[AppResources], ForgeRecordSinkInterface] | None = None,
    ) -> None:
        self._selector = ForgeSelector() if selector is None else selector
        self._inventory = JsonForgeInventory() if inventory is None else inventory
        self._load_config = load_config
        self._open_app = open_app
        self._sink = self.postgres_sink if sink is None else sink

    @staticmethod
    def postgres_sink(resources: AppResources) -> ForgeRecordSinkInterface:
        return PostgresForgeRecordRepository(resources.orm)

    async def run(
        self,
        *,
        forge: str,
        repository: str | None,
        classes: list[str] | None,
        since: str | None,
        per_page: int,
        clock_skew: float,
        as_json: bool,
    ) -> None:
        """Exit 0 when every selected class was captured, 1 when one could not be looked at or
        the capture could not run, 2 for arguments that name no capture."""
        try:
            cfg = self._load_config()
            name, problem = repository or "", ""
            if not name:
                name, problem = self._selector.repository_for(cfg, forge)
            if not name:
                raise ValueError(problem or "name it with --repo, or with [platform] repository")
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            typer.echo(f"could not tell which repository to read: {exc}", err=True)
            raise typer.Exit(1) from exc
        try:
            reader = self._selector.snapshot_reader(
                cfg, forge=forge, repository=name, per_page=per_page
            )
            async with self._open_app() as resources:
                loop = asyncio.get_running_loop()
                store = LedgerSnapshotStore(
                    self._sink(resources),
                    forge=reader.forge,
                    repository=reader.repository,
                    run=lambda call: asyncio.run_coroutine_threadsafe(call, loop).result(),
                )
                snapshot = ForgeSnapshot(
                    reader,
                    store,
                    clock_skew=timedelta(seconds=clock_skew),
                    inventory=self._inventory,
                )
                # The snapshot is synchronous; its calls back into the sink run on this loop.
                manifest = await asyncio.to_thread(snapshot.capture, classes=classes, since=since)
        except (SnapshotStoreError, OSError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1) from exc
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        if as_json:
            typer.echo(json.dumps(manifest, sort_keys=True))
        else:
            typer.echo(f"{manifest['forge']} {manifest['repository']} into the ledger")
            for name, entry in manifest["classes"].items():
                if entry["status"] == "captured":
                    typer.echo(
                        f"  {name}: {entry['observed']} observed, {entry['appended']} appended,"
                        f" {entry['records']} record(s)"
                    )
                elif entry["status"] == "could-not-look":
                    typer.echo(f"  {name}: COULD NOT LOOK: {entry['problem']}", err=True)
        if not manifest["complete"]:
            raise typer.Exit(1)
