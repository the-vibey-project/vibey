# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.billing_forecast_interface import (
    BillingForecastInterface,
)

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.services.billing_usage import BillingUsage


@dataclass(frozen=True, slots=True)
class BillingForecast(BillingForecastInterface):
    actual: BillingUsage
    planned_low: BillingUsage
    planned_high: BillingUsage
    completion_low: BillingUsage
    completion_high: BillingUsage
    unknowns: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "actual": self.actual.as_dict(),
            "planned_low": self.planned_low.as_dict(),
            "planned_high": self.planned_high.as_dict(),
            "completion_low": self.completion_low.as_dict(),
            "completion_high": self.completion_high.as_dict(),
            "unknowns": list(self.unknowns),
        }
