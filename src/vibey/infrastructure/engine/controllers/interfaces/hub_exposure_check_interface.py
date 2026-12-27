# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubExposureCheck` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.exposure_finding import ExposureFinding
    from vibey.infrastructure.engine.models.hub_settings import HubSettings
    from vibey.infrastructure.engine.services.interfaces.local_token_store_interface import (
        LocalTokenStoreInterface,
    )


@runtime_checkable
class HubExposureCheckInterface(Protocol):
    def run(self, settings: HubSettings, store: LocalTokenStoreInterface) -> ExposureFinding: ...
