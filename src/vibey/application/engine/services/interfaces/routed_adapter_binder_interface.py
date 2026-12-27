# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.run_routed import RunRouted


@runtime_checkable
class RoutedAdapterBinderInterface(Protocol):
    """Builds the adapter bound to the engine, seat and model a loop routed a job to,
    before the handler calls `start` (ADR-0046 §3, step 4)."""

    def bind(self, routed: RunRouted, *, job: JobRecord) -> EngineAdapterInterface:
        """The adapter for `routed`'s engine, seat and model, for `job`."""
        ...
