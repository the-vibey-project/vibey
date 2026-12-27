# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.engine_provider_interface import (
    EngineProviderInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class SelectingLoopProviderInterface(EngineProviderInterface, Protocol):
    """The contract of `application/engine/services/selecting_loop_provider.py`."""

    @property
    def pool(self) -> frozenset[EngineId]: ...

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface: ...
