# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composition-root resource contract.

``bootstrap.py`` owns concrete wiring, so lower layers must not import its
resource bundle.  This protocol is only for callers that need to pass the
assembled graph around without taking a dependency on the composition root.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.application.engine.interfaces import (
    Clock,
    ConductorPreflightInterface,
    DefectTriageInterface,
    EngineAdapter,
    GateNoticeServiceInterface,
    JobReadyNotifier,
    Logger,
)
from vibey.application.engine.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverWiring,
)
from vibey.application.engine.interfaces.failover import FailoverEventStore
from vibey.application.engine.interfaces.gates import HumanGateRepository
from vibey.application.engine.interfaces.ledger import LedgerReader
from vibey.domain.engine.engine import EngineId


@runtime_checkable
class ConnectingJobReadyNotifierInterface(JobReadyNotifier, Protocol):
    """A job-ready notifier that holds a connection the composition root opens and closes."""

    async def connect(self) -> None: ...

    async def close(self) -> None: ...


@runtime_checkable
class JobWakeupOpenerInterface(Protocol):
    """Opens and closes the job-ready wakeup, so the CLI never names a queue backend."""

    async def open(self) -> JobReadyNotifier:
        """A connected notifier for this process to wait on."""
        ...

    async def close(self, notifier: JobReadyNotifier) -> None:
        """Release what `open` returned; a notifier with nothing to release is left as it is."""
        ...


@runtime_checkable
class AppResourcesInterface(Protocol):
    """The named services assembled once by the application bootstrap."""

    @property
    def projects(self) -> object: ...

    @property
    def jobs(self) -> object: ...

    @property
    def wakeup(self) -> JobWakeupOpenerInterface: ...

    @property
    def gates(self) -> object: ...

    @property
    def ledger(self) -> object: ...

    @property
    def design_ledger(self) -> object: ...

    @property
    def design_specs(self) -> object: ...

    @property
    def visual_inventories(self) -> object: ...

    @property
    def build_ledger(self) -> object: ...

    @property
    def review_ledger(self) -> object: ...

    @property
    def deploy_review_ledger(self) -> object: ...

    @property
    def engine_health_repo(self) -> object: ...

    @property
    def rotation_cursors(self) -> object: ...

    @property
    def engine_health_service(self) -> object: ...

    @property
    def conductor_preflight(self) -> ConductorPreflightInterface: ...

    @property
    def engine_selector(self) -> object: ...

    @property
    def rotation_handoff(self) -> object: ...

    @property
    def engine_adapters(self) -> Mapping[EngineId, EngineAdapter]: ...

    @property
    def handoffs(self) -> object: ...

    @property
    def clock(self) -> Clock: ...

    @property
    def integration_lock(self) -> object | None: ...


@runtime_checkable
class EngineFailoverSeamsInterface(Protocol):
    """Composes the engine failover a worker runs with (ADR-0070)."""

    def compose(
        self,
        *,
        store: FailoverEventStore | None,
        ledger: LedgerReader,
        gates: HumanGateRepository,
        clock: Clock,
        repo_root: Path,
        operator_config: Path,
        probe_directory: Path,
        pool: frozenset[EngineId],
        logger: Logger,
        gate_notices: GateNoticeServiceInterface | None,
        notification_config: Mapping[str, object],
    ) -> EngineFailoverWiring:
        """The guard, prober and coordinator for one project's worker. `[failover]` is the
        operator's own, with only the four switches of the repository's `vibey.toml` over it (an
        argv key there is refused); the probe runs in the private, emptied `probe_directory` with a minimal environment.
        All None when failover is switched off or the resources carry no store to record it in. A target that is not in `pool` still
        composes (another worker may have failed the project over), and says so."""
        ...


@runtime_checkable
class WorkerGateSeamsInterface(Protocol):
    """Composes the gate-notice service and defect triage a worker runs with."""

    def compose(
        self, resources: object, logger: Logger
    ) -> tuple[GateNoticeServiceInterface, DefectTriageInterface | None]:
        """The notice service always; the triage only when the resources carry a failure
        history to read."""
        ...
