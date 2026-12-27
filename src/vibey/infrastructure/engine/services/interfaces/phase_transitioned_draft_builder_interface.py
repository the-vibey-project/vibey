# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.phase import Phase
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class PhaseTransitionedDraftBuilderInterface(Protocol):
    """Builds the `PhaseTransitioned` draft for a move that has just landed."""

    def build(
        self,
        settled: ProjectRecord,
        expected: Phase,
        guard: str | None,
        *,
        attribution: Mapping[str, object] | None = ...,
    ) -> LedgerEventDraft:
        """`settled` is the row the CAS returned; `expected` is the phase it left.
        `attribution` adds fields beside `from`, `to`, `cycle` and `guard`, never
        replacing one of them."""
        ...
