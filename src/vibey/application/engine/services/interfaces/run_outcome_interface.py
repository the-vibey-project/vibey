# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@runtime_checkable
class RunOutcomeInterface(Protocol):
    complete: bool

    capacity_rejected: bool

    capacity_state: str | None

    exit_code: int | None

    diagnostic_tail: str

    timed_out_after: timedelta | None

    def misconfiguration_gate(
        self, descriptor: Any, work_item_id: str | None
    ) -> HumanGateRequest | None:
        """Return the repair gate for backend exit 78, or ``None``."""
        ...
