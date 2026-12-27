# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.loop_membership_interface import (
    LoopMembershipInterface,
)
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.domain.engine.services.loop_membership import LoopMembership
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.service_adapter_factory_interface import (
    ServiceAdapterFactoryInterface,
)
from vibey.infrastructure.engine.services.service_engine_adapter import ServiceEngineAdapter


class ServiceAdapterFactory(ServiceAdapterFactoryInterface):
    """The static pool of service-mode adapters, all sharing one `LoopClient` (ADR-0046 §10).

    For callers that pick an engine without a loop's route step. A run they start carries no
    route id, so the loop derives the actual seat and model when it forwards it.
    """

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
        membership: LoopMembershipInterface | None = None,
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
        self._membership = membership or LoopMembership()

    def build(self, pool: frozenset[EngineId]) -> Mapping[EngineId, ServiceEngineAdapter]:
        adapters: dict[EngineId, ServiceEngineAdapter] = {}
        for engine_id in pool:
            descriptor = self._descriptors.get(engine_id)
            if descriptor is None:
                continue
            loop_id = self._membership.loop_of(descriptor)
            config = self._config.for_loop(loop_id)
            adapters[engine_id] = ServiceEngineAdapter(
                descriptor=descriptor,
                engine_id=engine_id,
                model=config.default_model if loop_id is Loop.SOVEREIGNLOOP else None,
                route_id=None,
                loop_id=loop_id,
                client=self._client,
                config=config,
                clock=self._clock,
                caller=self._caller,
                probe_cwd=self._probe_cwd,
                isolation=self._isolation,
                profile=self._profile,
                vibey=self._vibey,
            )
        return adapters
