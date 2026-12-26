# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from uuid import UUID

import typer

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.services.interfaces.ledger_exporter_interface import (
    LedgerExporterInterface,
)
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.ledger_exporter import LedgerExporter
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.forecast_billing_location import ForecastBillingLocation
from vibey.cli.engine.services.interfaces.forecast_billing_location_interface import (
    ForecastBillingLocationInterface,
)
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
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        billing_policy: PublicationPolicyInterface = PublicationPolicy.billing_policy(),
        billing_location: ForecastBillingLocationInterface | None = None,
    ) -> None:
        if presenter is None:
            presenter = LedgerPublicationSupport.presenter()
        self._policy = policy
        self._store = store
        self._chain = chain
        self._presenter = presenter
        self._open_app = open_app
        self._billing_policy = billing_policy
        self._billing_location = (
            ForecastBillingLocation() if billing_location is None else billing_location
        )

    async def run(self, project_id: UUID, out: Path | None, *, billing: bool = False) -> None:
        if out is None and not billing:
            raise typer.BadParameter(
                "the public shard has no default path; pass --out FILE (only --billing "
                "defaults, to the billing ledger vibey-gh forecast reads)",
                param_hint="--out",
            )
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
            target = (
                out
                if out is not None
                else self._forecast_ledger(project.project_id, project.repo_path)
            )
            shard = await exporter.export(project.project_id, project.name, target)
        typer.echo("\n".join(self._presenter.exported(shard, target)))

    def _forecast_ledger(self, project_id: UUID, repo_path: Path) -> Path:
        """The forecast's billing ledger for this project's repository.

        Refused when it holds another project's billing: replacing that would drop its
        spend from the forecast without a word (10.f).
        """
        try:
            path = self._billing_location.resolve(repo_path)
        except (OSError, ValueError, TypeError) as exc:
            typer.echo(f"cannot find the forecast's billing ledger for {repo_path}: {exc}")
            raise typer.Exit(1) from exc
        try:
            holder = self._store.read(path).header.project_id
        except InvalidLedgerShard:
            return path  # no file, or not a shard: replaced, as `--out` replaces
        if holder != project_id:
            typer.echo(
                f"{path} holds the billing ledger of project {holder}; pass --out to write "
                f"project {project_id}'s billing elsewhere"
            )
            raise typer.Exit(1)
        return path
