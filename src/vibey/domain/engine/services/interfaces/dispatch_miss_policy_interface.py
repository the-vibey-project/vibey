# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the dispatch-miss policy.

Mirrors `vibey/domain/dispatch_policy.py` (ADR-0016). Interfaces declare; they never consume. The
domain types are imported only under TYPE_CHECKING, never at run time.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dispatch_decision import DispatchDecision
    from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot


@runtime_checkable
class DispatchMissPolicyInterface(Protocol):
    """Decides whether a delivery whose claim missed is dropped or redelayed."""

    def decide(
        self, snapshot: DispatchSnapshot | None, message_seq: int, now: datetime
    ) -> DispatchDecision: ...
