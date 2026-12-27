# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerRotationPolicy` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_window import LedgerWindow


@runtime_checkable
class LedgerRotationPolicyInterface(Protocol):
    @property
    def standard_n(self) -> int | None: ...

    @property
    def segment_records(self) -> int: ...

    @property
    def codec(self) -> str: ...

    @property
    def archive_bucket(self) -> str: ...

    def next_window(self, *, latest_seq: int, sealed_through: int) -> LedgerWindow | None:
        """The window due to be sealed next, or None."""
        ...
