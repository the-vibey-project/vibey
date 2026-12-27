# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.phi_fit import PhiFit
    from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
        BillingUsageInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.delivery_forecast_interface import (
        DeliveryForecastInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.work_history_interface import (
        WorkHistoryInterface,
    )


@runtime_checkable
class DeliveryEstimatorInterface(Protocol):
    def calculate(
        self,
        history: WorkHistoryInterface,
        actual: BillingUsageInterface,
        *,
        state: Any,
        recorded_at: str,
        source_fingerprint: str,
        prior_records: Sequence[Mapping[str, object]] = ...,
        assumptions: Sequence[str] = ...,
        problems: Sequence[str] = ...,
        phi_fit: PhiFit | None = ...,
    ) -> DeliveryForecastInterface: ...
