# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.chain_verification import ChainVerification
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class LedgerChainInterface(Protocol):
    """Computes a project's chain and verifies events against it."""

    @property
    def scheme(self) -> str:
        """The domain-separation tag folded into every hash."""
        ...

    def genesis(self, project_id: UUID) -> str:
        """The link before seq 1."""
        ...

    def link(self, prev_link: str, event: LedgerEvent) -> str:
        """The link for `event`, given the one before it."""
        ...

    def verify(
        self,
        project_id: UUID,
        events: Sequence[LedgerEvent],
        *,
        prev_link: str | None = ...,
        anchors: Mapping[int, str] = ...,
    ) -> ChainVerification:
        """Walk `events` in seq order; report every disagreement, not the first."""
        ...
