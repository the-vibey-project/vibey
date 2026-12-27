# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

import typer

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_builder_interface import (
    LedgerSiteBuilderInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_writer_interface import (
    LedgerSiteWriterInterface,
)
from vibey.application.engine.services.ledger_site_builder import LedgerSiteBuilder
from vibey.cli.engine.services.interfaces.ledger_site_command_interface import (
    LedgerSiteCommandInterface,
)
from vibey.cli.engine.services.interfaces.publication_presenter_interface import (
    PublicationPresenterInterface,
)
from vibey.cli.engine.services.ledger_publication_support import LedgerPublicationSupport


class LedgerSiteCommand(LedgerSiteCommandInterface):
    """Builds the static JSON surface from a shard file. Opens no database."""

    def __init__(
        self,
        *,
        store: LedgerShardStoreInterface = LedgerPublicationSupport.SHARD_STORE,
        writer: LedgerSiteWriterInterface = LedgerPublicationSupport.SITE_WRITER,
        presenter: PublicationPresenterInterface | None = None,
    ) -> None:
        if presenter is None:
            presenter = LedgerPublicationSupport.presenter()
        self._store = store
        self._writer = writer
        self._presenter = presenter

    def run(self, source: Path, out: Path, *, json_only: bool) -> None:
        if not json_only:
            # A usage error, exit 2 -- the same code typer gives its own checks.
            raise typer.BadParameter(
                "the human-first record pages are not built yet; pass --json-only to "
                "build the JSON surface (one document per record, an index, a manifest)",
                param_hint="--json-only",
            )
        builder: LedgerSiteBuilderInterface = LedgerSiteBuilder(
            store=self._store, writer=self._writer
        )
        try:
            plan = builder.build(source, out)
        except InvalidLedgerShard as exc:
            typer.echo(f"invalid shard {source}: {exc}")
            raise typer.Exit(1) from exc
        typer.echo("\n".join(self._presenter.built(plan, out)))
