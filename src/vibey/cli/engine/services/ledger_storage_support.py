# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The typer functions of `vibey ledger tiers|archive|verify|restore` (vibey#114). None of
them removes, rewrites or retires a ledger row or a segment."""

from __future__ import annotations

import asyncio
import functools
from pathlib import Path
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.ledger_storage_support_interface import (
    LedgerStorageSupportInterface,
)

if TYPE_CHECKING:
    from vibey.cli.engine.services.ledger_storage_command import LedgerStorageCommand


class LedgerStorageSupport(LedgerStorageSupportInterface):
    @classmethod
    @functools.cache
    def ledger_storage_instance(cls) -> LedgerStorageCommand:
        from vibey.cli.engine.services.ledger_storage_command import LedgerStorageCommand

        return LedgerStorageCommand()

    @staticmethod
    def ledger_tiers(
        project_id: Annotated[
            UUID | None, typer.Argument(help="Project; defaults to the latest.")
        ] = None,
        as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
    ) -> None:
        """Show where a project's ledger stands: rotation, sealed segments, archive."""
        with Errors.guard():
            asyncio.run(
                LedgerStorageSupport.ledger_storage_instance().tiers(project_id, as_json=as_json)
            )

    @staticmethod
    def ledger_archive(
        project_id: Annotated[
            UUID | None, typer.Argument(help="Project; defaults to the latest.")
        ] = None,
        as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
    ) -> None:
        """Copy the sealed segments to the archive on the blob surface. Removes nothing."""
        with Errors.guard():
            asyncio.run(
                LedgerStorageSupport.ledger_storage_instance().archive(project_id, as_json=as_json)
            )

    @staticmethod
    def ledger_verify(
        project_id: Annotated[
            UUID | None, typer.Argument(help="Project; defaults to the latest.")
        ] = None,
        deep: Annotated[
            bool,
            typer.Option(
                "--deep",
                help="Also decompress every segment and compare its records.",
            ),
        ] = False,
        as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
    ) -> None:
        """Verify the sealed segments and the archive by hash walk; exit 1 on any finding."""
        with Errors.guard():
            asyncio.run(
                LedgerStorageSupport.ledger_storage_instance().verify(
                    project_id, deep=deep, as_json=as_json
                )
            )

    @staticmethod
    def ledger_restore(
        project_id: Annotated[UUID, typer.Argument(help="The archived project.")],
        out: Annotated[Path, typer.Option("--out", "-o", help="A new file for the ledger lines.")],
        bucket: Annotated[
            str | None,
            typer.Option("--bucket", help="Archive bucket; defaults to the project's."),
        ] = None,
        as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
    ) -> None:
        """Rebuild the archived records into a file, verified first. Writes no database row."""
        with Errors.guard():
            asyncio.run(
                LedgerStorageSupport.ledger_storage_instance().restore(
                    project_id, out=out, bucket=bucket, as_json=as_json
                )
            )
