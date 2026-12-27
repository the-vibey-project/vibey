# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeliveryEstimateLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.delivery_forecast_interface import (
        DeliveryForecastInterface,
    )


@runtime_checkable
class DeliveryEstimateLedgerInterface(Protocol):
    def read(self, path: Path) -> tuple[Mapping[str, object], ...]: ...

    def record(self, forecast: DeliveryForecastInterface, path: Path) -> bool: ...

    def write_report(
        self, forecast: DeliveryForecastInterface, path: Path, predictions: str | None = None
    ) -> None: ...
