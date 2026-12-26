# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final
from uuid import UUID

import typer

from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_writer_interface import (
    LedgerSiteWriterInterface,
)
from vibey.cli.engine.services.interfaces.ledger_publication_support_interface import (
    LedgerPublicationSupportInterface,
)
from vibey.cli.engine.services.publication_presenter import PublicationPresenter
from vibey.domain.engine.services.interfaces.publication_policy_interface import (
    PublicationPolicyInterface,
)
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.repositories.jsonl_shard_store import JsonlShardStore
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.static_site_writer import StaticSiteWriter

if TYPE_CHECKING:
    from vibey.cli.engine.services.ledger_export_command import LedgerExportCommand
    from vibey.cli.engine.services.ledger_site_command import LedgerSiteCommand


class LedgerPublicationSupport(LedgerPublicationSupportInterface):
    """`vibey ledger export` and `vibey ledger site`: publish a project's ledger.

    Sub-doctrine 7.a says anyone can search the ledger -- the full ledger where a
    deployment holds it, or the shard a repository holds. These two commands make the
    shard and the static surface built from it:

    - `vibey ledger export PROJECT --out FILE` reads the project's whole ledger (it
      needs the database), runs every event through the default-deny publication
      policy with credential redaction on top, and writes the shard: a header line,
      then the published records. It prints how many events it published, how many
      the policy withheld and why, what it removed from inside published records,
      and the ledger's chain head.
    - `vibey ledger site --from FILE --out DIR --json-only` needs no database. It
      checks the shard and writes `records/<event_id>.json`, `index.json` and
      `manifest.json`. `--json-only` is required for now: the human-first record
      pages come next, and a script written today must not change meaning the day
      they arrive.
    """

    PUBLIC_POLICY: Final[PublicationPolicyInterface] = PublicationPolicy(
        PublicationPolicy.default_rules(), redactor=CredentialRedactor.credential_redactor()
    )

    """The default-deny rules with credential redaction on top: what `export` applies."""

    SHARD_STORE: Final[LedgerShardStoreInterface] = JsonlShardStore()

    SITE_WRITER: Final[LedgerSiteWriterInterface] = StaticSiteWriter()

    @classmethod
    @functools.cache
    def presenter(cls) -> PublicationPresenter:
        return PublicationPresenter()

    @classmethod
    @functools.cache
    def ledger_export_instance(cls) -> LedgerExportCommand:
        from vibey.cli.engine.services.ledger_export_command import LedgerExportCommand

        return LedgerExportCommand()

    """The command `vibey ledger export` runs. Annotated with the interface so `mypy
--strict` checks the class against its declared seam."""

    @classmethod
    @functools.cache
    def ledger_site_instance(cls) -> LedgerSiteCommand:
        from vibey.cli.engine.services.ledger_site_command import LedgerSiteCommand

        return LedgerSiteCommand()

    """The command `vibey ledger site` runs."""

    @staticmethod
    def ledger_export(
        project_id: Annotated[UUID, typer.Argument(help="The project whose ledger to publish.")],
        out: Annotated[
            Path | None,
            typer.Option(
                "--out",
                "-o",
                dir_okay=False,
                help="The shard file to write (JSON Lines). Replaced if it exists. Required "
                "for the public shard; with --billing it defaults to the billing ledger "
                "vibey-gh forecast reads ([estimate.forecast] billing_ledger in the "
                "repository's .vibey-gh.toml, default .vibey/billing-ledger.jsonl).",
            ),
        ] = None,
        billing: Annotated[
            bool,
            typer.Option(
                "--billing",
                help="Write the operator-scoped billing projection for vibey-gh forecast.",
            ),
        ] = False,
    ) -> None:
        """Write a project's public shard, or the operator billing projection, by default
        where vibey-gh forecast reads it."""
        # A module-level function because typer builds a command's options from a
        # plain function's signature. It holds no logic; the command class does.
        asyncio.run(
            LedgerPublicationSupport.ledger_export_instance().run(project_id, out, billing=billing)
        )

    @staticmethod
    def ledger_site(
        source: Annotated[
            Path,
            typer.Option(
                "--from",
                exists=True,
                dir_okay=False,
                readable=True,
                help="A shard file written by `vibey ledger export`.",
            ),
        ],
        out: Annotated[
            Path,
            typer.Option(
                "--out", "-o", file_okay=False, help="The directory to write the site into."
            ),
        ],
        json_only: Annotated[
            bool,
            typer.Option(
                "--json-only",
                help="Build the JSON surface: records/<event_id>.json, index.json, manifest.json. "
                "Required until the human-first record pages exist.",
            ),
        ] = False,
    ) -> None:
        """Build the static site of a published shard. Needs no database."""
        # A module-level function because typer builds a command's options from a
        # plain function's signature. It holds no logic; the command class does.
        LedgerPublicationSupport.ledger_site_instance().run(source, out, json_only=json_only)
