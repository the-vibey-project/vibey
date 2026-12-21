# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerPublicationSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.ledger_export_command_interface import (
        LedgerExportCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.ledger_site_command_interface import (
        LedgerSiteCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.publication_presenter_interface import (
        PublicationPresenterInterface,
    )


@runtime_checkable
class LedgerPublicationSupportInterface(Protocol):
    @classmethod
    def presenter(cls) -> PublicationPresenterInterface: ...

    @classmethod
    def ledger_export_instance(cls) -> LedgerExportCommandInterface: ...

    @classmethod
    def ledger_site_instance(cls) -> LedgerSiteCommandInterface: ...

    @staticmethod
    def ledger_export(project_id: UUID, out: Path, billing: bool = ...) -> None:
        """Write a project's public shard, or the explicit operator billing projection."""
        ...

    @staticmethod
    def ledger_site(source: Path, out: Path, json_only: bool = ...) -> None:
        """Build the static site of a published shard. Needs no database."""
        ...
