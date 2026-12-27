# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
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
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.application.engine.services.loop_selector import LoopSelector
from vibey.application.engine.services.selecting_loop_provider import SelectingLoopProvider
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.interfaces.service_mode_composition_interface import (
    ServiceModeCompositionInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.loop_command_executor import LoopCommandExecutor
from vibey.infrastructure.engine.services.routed_adapter_binder import RoutedAdapterBinder
from vibey.infrastructure.engine.services.service_adapter_factory import ServiceAdapterFactory


class ServiceModeComposition(ServiceModeCompositionInterface):
    """Engines reached through the two loops (ADR-0046 §10), over one `LoopClient`."""

    def __init__(
        self,
        *,
        client: LoopClientInterface,
        config: LoopServicesConfigInterface,
        clock: ClockInterface,
        caller: str,
        probe_cwd: Path,
    ) -> None:
        self._client = client
        self._config = config
        self._clock = clock
        self._caller = caller
        self._probe_cwd = probe_cwd

    def adapters(self, pool: frozenset[EngineId]) -> Mapping[EngineId, EngineAdapterInterface]:
        return ServiceAdapterFactory(
            client=self._client,
            config=self._config,
            clock=self._clock,
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
            caller=self._caller,
            probe_cwd=self._probe_cwd,
        ).build(pool)

    def refuse_what_a_seat_host_would_drop(self, project_config: Mapping[str, object]) -> None:
        # A run request carries no environment and no launcher: running on regardless would
        # drop a declared protection without saying so (12.h).
        level = ContainerIsolation.from_config(project_config).level
        dropped = [f"isolation.level = {level.value}"] if level.value != "worktree" else []
        if "engine_environment" in project_config:
            dropped.append("engine_environment")
        if dropped:
            raise ValueError(
                f"engines.invocation is service, which cannot honour {' and '.join(dropped)}: "
                "remove the declaration, or set VIBEY_ENGINE_INVOCATION=subprocess"
            )

    def claude_process(
        self,
        project_config: Mapping[str, object],
        *,
        cwd: Path,
        max_turns: int,
        max_dollars: float,
        spend_recorder: ClaudeloopProcess.SpendRecorder | None,
    ) -> tuple[ClaudeLoopProcess, IsolationLevel]:
        self.refuse_what_a_seat_host_would_drop(project_config)
        # claudeloop is paidloop's default adapter (ADR-0107): the pinned command goes to the
        # loop that runs that binary, whatever `--provider` chose it.
        descriptor = ClaudeloopLocalDescriptors.CLAUDELOOP
        executor = LoopCommandExecutor(
            loop_id=Loop.PAIDLOOP,
            engine_id=descriptor.engine_id.value,
            binary=descriptor.binary,
            client=self._client,
            config=self._config.paidloop,
            clock=self._clock,
            caller=self._caller,
            cwd=str(cwd),
        )
        process = ClaudeLoopProcess(
            executor=executor,
            max_turns=max_turns,
            max_dollars=max_dollars,
            spend_recorder=spend_recorder,
        )
        return process, IsolationLevel.WORKTREE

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
    ) -> SelectingLoopProvider:
        descriptors = ClaudeloopLocalDescriptors.by_engine_id()
        ledger = PostgresReviewLedger(resources.ledger, phase=Phase.BUILD)
        return SelectingLoopProvider(
            selector=resources.engine_selector,
            loop_selector=LoopSelector(descriptors=descriptors),
            routing=self._client,
            binder=RoutedAdapterBinder(
                client=self._client,
                config=self._config,
                clock=resources.clock,
                descriptors=descriptors,
                caller=owner,
                probe_cwd=self._probe_cwd,
            ),
            health=resources.engine_health_service,
            adapters=adapters,
            jobs=resources.jobs,
            decisions=ledger,
            clock=resources.clock,
            owner=owner,
            allow_list=allow_list,
            route_wait=timedelta(
                seconds=max(
                    self._config.sovereignloop.route_wait_seconds,
                    self._config.paidloop.route_wait_seconds,
                )
            ),
            local_engines=local_engines,
            metrics=metrics,
            dispatch=dispatch,
            failover=failover,
            failover_prober=failover_prober,
        )
