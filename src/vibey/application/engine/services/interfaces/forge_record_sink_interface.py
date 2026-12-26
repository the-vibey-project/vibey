# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow


@runtime_checkable
class ForgeRecordSinkInterface(Protocol):
    """Where sealed forge records live (ADR-0112). Append-only: nothing is rewritten."""

    async def chain(self, forge: str, repository: str, forge_class: str) -> Sequence[str]:
        """The canonical records of one chain, in chain order."""
        ...

    async def append(self, rows: Sequence[ForgeRecordRow]) -> int:
        """Keep each row whose `sha256` is not already held, all or none; return how many.

        A row that would take a position another record holds is refused: two writers
        extending one chain must not both succeed.
        """
        ...

    async def latest_manifest(self, forge: str, repository: str) -> str | None:
        """The manifest of the last completed capture, as it was written, or `None`."""
        ...

    async def append_manifest(
        self, forge: str, repository: str, captured_at: str, manifest: str
    ) -> int:
        """Keep one capture's manifest and return its position for this repository."""
        ...
