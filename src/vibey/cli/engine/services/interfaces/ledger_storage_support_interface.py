# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerStorageSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.ledger_storage_command_interface import (
        LedgerStorageCommandInterface,
    )


@runtime_checkable
class LedgerStorageSupportInterface(Protocol):
    @classmethod
    def ledger_storage_instance(cls) -> LedgerStorageCommandInterface: ...

    @staticmethod
    def ledger_tiers(project_id: UUID | None = ..., as_json: bool = ...) -> None:
        """Show where a project's ledger stands in its storage tiers."""
        ...

    @staticmethod
    def ledger_archive(project_id: UUID | None = ..., as_json: bool = ...) -> None:
        """Copy sealed segments to the archive on the blob surface."""
        ...

    @staticmethod
    def ledger_verify(project_id: UUID | None = ..., deep: bool = ..., as_json: bool = ...) -> None:
        """Verify the sealed segments and the archive by hash walk."""
        ...

    @staticmethod
    def ledger_restore(
        project_id: UUID, out: Path, bucket: str | None = ..., as_json: bool = ...
    ) -> None:
        """Rebuild a project's archived ledger records into a file."""
        ...
