# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.billing_forecast_interface import (
        BillingForecastInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
        BillingUsageInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.delivery_track_record_interface import (
        DeliveryTrackRecordInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.work_history_interface import (
        WorkHistoryInterface,
    )


@runtime_checkable
class DeliveryForecastInterface(Protocol):
    @property
    def recorded_at(self) -> str: ...

    @property
    def source_fingerprint(self) -> str: ...

    @property
    def history(self) -> WorkHistoryInterface: ...

    @property
    def actual_usage(self) -> BillingUsageInterface: ...

    @property
    def billing(self) -> BillingForecastInterface: ...

    @property
    def state(self) -> Any: ...

    @property
    def phi_product(self) -> float: ...

    @property
    def phi(self) -> tuple[tuple[str, float | None, float], ...]: ...

    @property
    def time_days_low(self) -> float | None: ...

    @property
    def time_days_high(self) -> float | None: ...

    @property
    def first_repair(self) -> tuple[str, ...]: ...

    @property
    def track_record(self) -> DeliveryTrackRecordInterface: ...

    @property
    def assumptions(self) -> tuple[str, ...]: ...

    @property
    def problems(self) -> tuple[str, ...]: ...

    def as_dict(self) -> dict[str, object]: ...

    def lines(self) -> list[str]: ...

    def event_payload(self) -> Mapping[str, object]: ...

    def published_lines(self) -> list[str]: ...
