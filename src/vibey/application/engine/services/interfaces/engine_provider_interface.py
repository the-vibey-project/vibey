# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The vendor runner seam. Every *loop CLI shape lives behind this."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineProviderInterface(Protocol):
    """Picks the engine a claimed job runs on, and says which engines this
    worker has at all. ``application/engine_selection.py`` implements it.

    ``pool`` is configuration -- the worker's configured adapters narrowed by
    the ``--engines`` allow-list -- never live health. Handlers that must
    apply a pool-shaped rule (the verify-independence waiver) read it here,
    so "what engines does this worker have" has exactly one answer.
    """

    @property
    def pool(self) -> frozenset[EngineId]: ...

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface: ...
