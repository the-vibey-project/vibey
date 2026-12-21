# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.engine_failover_wiring import EngineFailoverWiring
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
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineFailoverSeamsInterface(Protocol):
    """Composes the engine failover a worker runs with (ADR-0070)."""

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
        """The guard, prober and coordinator for one project's worker. `[failover]` is the
        operator's own, with only the four switches of the repository's `vibey.toml` over it (an
        argv key there is refused); the probe runs in the private, emptied `probe_directory` with a minimal environment.
        All None when failover is switched off or the resources carry no store to record it in. A target that is not in `pool` still
        composes (another worker may have failed the project over), and says so."""
        ...
