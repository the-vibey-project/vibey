# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
        BillingUsageInterface,
    )


@runtime_checkable
class BillingForecastInterface(Protocol):
    @property
    def actual(self) -> BillingUsageInterface: ...

    @property
    def planned_low(self) -> BillingUsageInterface: ...

    @property
    def planned_high(self) -> BillingUsageInterface: ...

    @property
    def completion_low(self) -> BillingUsageInterface: ...

    @property
    def completion_high(self) -> BillingUsageInterface: ...

    @property
    def unknowns(self) -> tuple[str, ...]: ...

    def as_dict(self) -> dict[str, object]: ...
