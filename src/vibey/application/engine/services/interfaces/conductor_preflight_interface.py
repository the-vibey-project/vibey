# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.startup_preflight_report import StartupPreflightReport
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class ConductorPreflightInterface(Protocol):
    """Refresh every configured engine and evaluate the run before work starts."""

    async def run(
        self, *, project_id: UUID, adapters: Mapping[EngineId, EngineAdapterInterface]
    ) -> StartupPreflightReport: ...
