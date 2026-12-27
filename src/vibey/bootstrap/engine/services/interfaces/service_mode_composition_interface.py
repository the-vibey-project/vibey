# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.application.engine.services.interfaces.engine_dispatch_service_interface import (
        EngineDispatchServiceInterface,
    )
    from vibey.application.engine.services.interfaces.engine_failover_guard_interface import (
        EngineFailoverGuardInterface,
    )
    from vibey.application.engine.services.interfaces.engine_failover_prober_interface import (
        EngineFailoverProberInterface,
    )
    from vibey.application.engine.services.interfaces.selecting_loop_provider_interface import (
        SelectingLoopProviderInterface,
    )
    from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
        TelemetryMetricsInterface,
    )
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.services.interfaces.claude_loop_process_interface import (
        ClaudeLoopProcessInterface,
    )


@runtime_checkable
class ServiceModeCompositionInterface(Protocol):
    """What `engines.invocation = "service"` composes in place of local processes."""

    def adapters(self, pool: frozenset[EngineId]) -> Mapping[EngineId, EngineAdapterInterface]:
        """One service adapter per pool engine, over the one loop client."""
        ...

    def refuse_what_a_seat_host_would_drop(self, project_config: Mapping[str, object]) -> None:
        """Raise for a declared protection that a run sent over the bus cannot carry."""
        ...

    def claude_process(
        self,
        project_config: Mapping[str, object],
        *,
        cwd: Path,
        max_turns: int,
        max_dollars: float,
        spend_recorder: Callable[[int, float], Awaitable[None]] | None,
    ) -> tuple[ClaudeLoopProcessInterface, IsolationLevel]:
        """DESIGN's and DECOMPOSE's session, its pinned command run through paidloop."""
        ...

    def provider(
        self,
        resources: AppResources,
        *,
        adapters: Mapping[EngineId, EngineAdapterInterface],
        owner: str,
        allow_list: frozenset[EngineId] | None,
        local_engines: tuple[EngineId, ...],
        metrics: TelemetryMetricsInterface | None = None,
        dispatch: EngineDispatchServiceInterface | None = None,
        failover: EngineFailoverGuardInterface | None = None,
        failover_prober: EngineFailoverProberInterface | None = None,
    ) -> SelectingLoopProviderInterface:
        """The provider that asks each loop which engine takes a job."""
        ...
