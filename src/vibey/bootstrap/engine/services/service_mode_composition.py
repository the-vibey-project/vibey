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
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.domain.engine.services.loop_profile_declaration import LoopProfileDeclaration
from vibey.domain.engine.services.run_profile_digest import RunProfileDigest
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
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
        vibey: str = "vibey",
    ) -> None:
        self._client = client
        self._config = config
        self._clock = clock
        self._caller = caller
        self._probe_cwd = probe_cwd
        self._vibey = vibey

    def adapters(
        self, pool: frozenset[EngineId], project_config: Mapping[str, object] | None = None
    ) -> Mapping[EngineId, EngineAdapterInterface]:
        level, profile = self.declared(project_config or {})
        return ServiceAdapterFactory(
            client=self._client,
            config=self._config,
            clock=self._clock,
            descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
            caller=self._caller,
            probe_cwd=self._probe_cwd,
            isolation=level,
            profile=profile,
            vibey=self._vibey,
        ).build(pool)

    def declared(
        self, project_config: Mapping[str, object]
    ) -> tuple[IsolationLevel, RunProfileRef | None]:
        """The isolation the project's runs get and the loop profile that gives it (ADR-0139).

        A run request sets no environment, so whatever the project declares must be declared
        by a `[loop_services.profiles]` table too, named by the project's `[loop_profile]`.
        Running on without one would drop a declared protection without saying so (12.h)."""
        level = ContainerIsolation.from_config(project_config).level
        environment = project_config.get("engine_environment")
        name = LoopProfileDeclaration().name_from(project_config)
        if name is None:
            dropped = [f"isolation.level = {level.value}"] if level.value != "worktree" else []
            if "engine_environment" in project_config:
                dropped.append("engine_environment")
            if dropped:
                raise ValueError(
                    f"engines.invocation is service, which cannot honour {' and '.join(dropped)} "
                    "without a loop profile: declare the same under "
                    "[loop_services.profiles.<name>] in the loop service's configuration and name it "
                    'with [loop_profile] name = "<name>", or set VIBEY_ENGINE_INVOCATION=subprocess'
                )
            return level, None
        # The same checks an in-process worker makes, so a bad declaration stops here too.
        EngineEnvironmentPolicy.from_config(project_config)
        digest = RunProfileDigest().digest(project_config.get("isolation"), environment)
        return level, RunProfileRef(name, digest)

    def claude_process(
        self,
        project_config: Mapping[str, object],
        *,
        cwd: Path,
        max_turns: int,
        max_dollars: float,
        spend_recorder: ClaudeloopProcess.SpendRecorder | None,
    ) -> tuple[ClaudeLoopProcess, IsolationLevel]:
        level, profile = self.declared(project_config)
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
            profile=profile,
        )
        process = ClaudeLoopProcess(
            executor=executor,
            max_turns=max_turns,
            max_dollars=max_dollars,
            spend_recorder=spend_recorder,
        )
        # A `vm` project's command sessions stay on the host, as `ClaudeLoopProcessFactory`.
        given = level if level is IsolationLevel.CONTAINER else IsolationLevel.WORKTREE
        return process, given

    def provider(
        self,
        resources: AppResources,
        *,
        adapters: Mapping[EngineId, EngineAdapterInterface],
        owner: str,
        allow_list: frozenset[EngineId] | None,
        local_engines: tuple[EngineId, ...],
        project_config: Mapping[str, object] | None = None,
        metrics: TelemetryMetricsInterface | None = None,
        dispatch: EngineDispatchServiceInterface | None = None,
        failover: EngineFailoverGuardInterface | None = None,
        failover_prober: EngineFailoverProberInterface | None = None,
        standby: frozenset[EngineId] = frozenset(),
    ) -> SelectingLoopProvider:
        descriptors = ClaudeloopLocalDescriptors.by_engine_id()
        level, profile = self.declared(project_config or {})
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
                isolation=level,
                profile=profile,
                vibey=self._vibey,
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
            standby=standby,
        )
