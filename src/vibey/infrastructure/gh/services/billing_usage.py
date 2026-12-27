# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
    BillingUsageInterface,
)

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class BillingUsage(BillingUsageInterface):
    """Cumulative conductor usage; ``None`` means no source measured that dimension."""

    elapsed_seconds: float | None = None
    dollars: float | None = None
    turn_completed_events: int | None = None
    budget_turns: int | None = None
    ledger_events: int | None = None
    phase_transition_events: int | None = None
    capacity_rejections: int | None = None
    handoffs: int | None = None
    tool_invocations: int | None = None
    file_edits: int | None = None
    artifacts_produced: int | None = None
    generation_seconds: float | None = None
    """The local lane's server compute, ``prompt_ms + predicted_ms``, in seconds."""

    def as_dict(self) -> dict[str, object]:
        from vibey.infrastructure.gh.services.delivery_estimate import DeliveryEstimate

        return {field: getattr(self, field) for field in DeliveryEstimate.BILLING_USAGE_FIELDS}
