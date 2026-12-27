# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)
from vibey.infrastructure.engine.services.service_engine_adapter import ServiceEngineAdapter


class RoutedAdapterBinder(RoutedAdapterBinderInterface):
    """One adapter per routed job, bound to what the loop answered (ADR-0046 §3, step 4)."""

    def __init__(
        self,
        *,
        client: LoopClientInterface,
        config: LoopServicesConfigInterface,
        clock: ClockInterface,
        descriptors: Mapping[EngineId, EngineDescriptor],
        caller: str,
        probe_cwd: Path,
        isolation: IsolationLevel = IsolationLevel.WORKTREE,
        profile: RunProfileRef | None = None,
        vibey: str = "vibey",
    ) -> None:
        self._client = client
        self._config = config
        self._clock = clock
        self._descriptors = descriptors
        self._caller = caller
        self._probe_cwd = probe_cwd
        self._isolation = isolation
        self._profile = profile
        self._vibey = vibey

    def bind(self, routed: RunRouted, *, job: JobRecord) -> ServiceEngineAdapter:
        descriptor = next(
            (d for e, d in self._descriptors.items() if e.value == routed.engine_id), None
        )
        if descriptor is None:
            raise ValueError(f"routed engine {routed.engine_id} has no configured descriptor")
        return ServiceEngineAdapter(
            descriptor=descriptor,
            engine_id=descriptor.engine_id,
            model=routed.model,
            route_id=routed.route_id,
            loop_id=routed.loop_id,
            client=self._client,
            config=self._config.for_loop(routed.loop_id),
            clock=self._clock,
            caller=self._caller,
            probe_cwd=self._probe_cwd,
            isolation=self._isolation,
            profile=self._profile,
            vibey=self._vibey,
        )
