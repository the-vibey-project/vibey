# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Noloss` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_mode import GateMode
    from vibey.domain.engine.models.gate_result import GateResult
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class NolossInterface(Protocol):
    @staticmethod
    def verify(
        *,
        ledger: Sequence[LedgerEvent],
        brief: HandoffBrief,
        ref: Any,
        budget: Any,
        spec_constraints: Sequence[str] = ...,
        mode: GateMode = ...,
        attempts: int = ...,
    ) -> GateResult:
        """Pure. No model call. This function is the reason rotation is safe."""
        ...
