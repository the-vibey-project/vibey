# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the ledger's storage verbs do; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_archive_report import LedgerArchiveReport
    from vibey.application.engine.models.ledger_restore_result import LedgerRestoreResult
    from vibey.application.engine.models.ledger_tier_status import LedgerTierStatus
    from vibey.application.engine.models.ledger_verify_report import LedgerVerifyReport
    from vibey.domain.engine.services.interfaces.ledger_rotation_policy_interface import (
        LedgerRotationPolicyInterface,
    )


@runtime_checkable
class LedgerStorageInterface(Protocol):
    """None of these removes, rewrites or retires a ledger row or a segment."""

    async def status(
        self, project_id: UUID, policy: LedgerRotationPolicyInterface, *, archive: bool
    ) -> LedgerTierStatus:
        """Where the ledger stands; `archive` says whether there is an archive to read."""
        ...

    async def archive(self, project_id: UUID, *, bucket: str) -> LedgerArchiveReport:
        """Copy the sealed segments to the archive, only if their hash walk is clean."""
        ...

    async def verify(
        self, project_id: UUID, *, bucket: str, archive: bool, deep: bool
    ) -> LedgerVerifyReport:
        """Walk the database's segments and, with `archive`, the archived ones."""
        ...

    async def restore(self, project_id: UUID, *, bucket: str) -> LedgerRestoreResult:
        """Rebuild the archived records, deep verified, from the archive alone."""
        ...
