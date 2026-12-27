# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from pathlib import Path

from vibey.application.engine.models.engine_failover_wiring import EngineFailoverWiring
from vibey.application.engine.services.engine_failover_coordinator import EngineFailoverCoordinator
from vibey.application.engine.services.engine_failover_guard import EngineFailoverGuard
from vibey.application.engine.services.engine_failover_prober import EngineFailoverProber
from vibey.application.engine.services.engine_failover_service import EngineFailoverService
from vibey.application.engine.services.failover_handoff_gate import FailoverHandoffGate
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.bootstrap.engine.services.interfaces.engine_failover_seams_interface import (
    EngineFailoverSeamsInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.engine import Engine
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.failover_settings_loader import FailoverSettingsLoader
from vibey.infrastructure.engine.services.probe_directory import ProbeDirectory
from vibey.infrastructure.engine.services.subprocess_port import SubprocessPort


class EngineFailoverSeams(EngineFailoverSeamsInterface):
    """The engine failover one project's worker composes (ADR-0070).

    Declared by `bootstrap_interface.EngineFailoverSeamsInterface`. `[failover]` is read
    from the project's own `vibey.toml` -- the file the driver-level failover reads from
    its working directory -- so the two levels of failover answer to one table. It is read
    once, here, at worker build: a malformed table stops the worker before any job runs.
    """

    def compose(
        self,
        *,
        store: FailoverEventStoreInterface | None,
        ledger: LedgerReaderInterface,
        gates: HumanGateRepositoryInterface,
        clock: ClockInterface,
        repo_root: Path,
        operator_config: Path,
        probe_directory: Path,
        pool: frozenset[EngineId],
        logger: LoggerInterface,
        gate_notices: GateNoticeServiceInterface | None,
        notification_config: Mapping[str, object],
    ) -> EngineFailoverWiring:
        settings = FailoverSettingsLoader().load_layered(operator_config, repo_root / "vibey.toml")
        if store is None or not settings.enabled:
            return EngineFailoverWiring(None, None, None)
        if Engine.engine_id_parser().known(settings.target_engine) not in pool:
            # ADR-0107's default: the sovereign engine is not switched on. A rejection then
            # records no failover and starts no runner nobody enabled (12.d); say so once.
            logger.info(
                "engine_failover.target_off",
                target=settings.target_engine,
                pool=sorted(engine.value for engine in pool),
            )
        service = EngineFailoverService(settings=settings, ledger=ledger, store=store, clock=clock)
        gate = FailoverHandoffGate(ledger=ledger)
        # The default probe is a Claude Code probe, so it is evidence only for claudeloop
        # (10.f): another engine's exhaustion is left to rotation, never to a probe that
        # says nothing about it.
        probeable = frozenset({Engine.paid_default_engine()})
        return EngineFailoverWiring(
            guard=EngineFailoverGuard(service=service, settings=settings),
            prober=EngineFailoverProber(
                service=service,
                settings=settings,
                gate=gate,
                gates=gates,
                processes=SubprocessPort(
                    environment=ChildEnvironment(ChildEnvironment.system_environment())
                ),
                clock=clock,
                probeable=probeable,
                workspace=ProbeDirectory(probe_directory),
                notices=gate_notices,
                notification_config=notification_config,
                logger=logger,
            ),
            coordinator=EngineFailoverCoordinator(
                service=service,
                settings=settings,
                gate=gate,
                pool=pool,
                probeable=probeable,
                logger=logger,
            ),
        )
