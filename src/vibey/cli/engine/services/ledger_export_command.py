# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from uuid import UUID

import typer

from vibey.application.engine.services.interfaces.ledger_exporter_interface import (
    LedgerExporterInterface,
)
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.ledger_exporter import LedgerExporter
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.ledger_export_command_interface import (
    LedgerExportCommandInterface,
)
from vibey.cli.engine.services.interfaces.publication_presenter_interface import (
    PublicationPresenterInterface,
)
from vibey.cli.engine.services.ledger_publication_support import LedgerPublicationSupport
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.publication_policy_interface import (
    PublicationPolicyInterface,
)
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.domain.engine.services.publication_policy import PublicationPolicy


class LedgerExportCommand(LedgerExportCommandInterface):
    """Resolves the project, exports its shard, prints what happened."""

    def __init__(
        self,
        *,
        policy: PublicationPolicyInterface = LedgerPublicationSupport.PUBLIC_POLICY,
        store: LedgerShardStoreInterface = LedgerPublicationSupport.SHARD_STORE,
        chain: LedgerChainInterface = LedgerChain.ledger_chain(),
        presenter: PublicationPresenterInterface | None = None,
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
        billing_policy: PublicationPolicyInterface = PublicationPolicy.billing_policy(),
    ) -> None:
        if presenter is None:
            presenter = LedgerPublicationSupport.presenter()
        self._policy = policy
        self._store = store
        self._chain = chain
        self._presenter = presenter
        self._open_app = open_app
        self._billing_policy = billing_policy

    async def run(self, project_id: UUID, out: Path, *, billing: bool = False) -> None:
        async with self._open_app() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                typer.echo(f"unknown project {project_id}")
                raise typer.Exit(1)
            policy = self._billing_policy if billing else self._policy
            exporter: LedgerExporterInterface = LedgerExporter(
                ledger=resources.ledger, store=self._store, policy=policy, chain=self._chain
            )
            # The name and the id, never the row: `repo_path` is never published.
            shard = await exporter.export(project.project_id, project.name, out)
        typer.echo("\n".join(self._presenter.exported(shard, out)))
