# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol

from vibey.application.engine.services.interfaces.acp_session_repository_interface import (
    AcpSessionRepositoryInterface,
)
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.deployment_start_store_interface import (
    DeploymentStartStoreInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_skip_store_interface import (
    DesignSkipStoreInterface,
)
from vibey.application.engine.services.interfaces.engine_dispatch_store_port_interface import (
    EngineDispatchStorePortInterface,
)
from vibey.application.engine.services.interfaces.engine_health_repository_interface import (
    EngineHealthRepositoryInterface,
)
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)
from vibey.application.engine.services.interfaces.handoff_store_interface import (
    HandoffStoreInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.integration_lock_interface import (
    IntegrationLockInterface,
)
from vibey.application.engine.services.interfaces.job_failure_history_interface import (
    JobFailureHistoryInterface,
)
from vibey.application.engine.services.interfaces.job_priority_store_interface import (
    JobPriorityStoreInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_abandonment_store_interface import (
    ProjectAbandonmentStoreInterface,
)
from vibey.application.engine.services.interfaces.project_budget_store_interface import (
    ProjectBudgetStoreInterface,
)
from vibey.application.engine.services.interfaces.project_config_store_interface import (
    ProjectConfigStoreInterface,
)
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.application.engine.services.interfaces.queue_reap_store_interface import (
    QueueReapStoreInterface,
)
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ultra_control_store_interface import (
    UltraControlStoreInterface,
)
from vibey.application.engine.services.interfaces.web_audit_port_interface import (
    WebAuditPortInterface,
)
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.ledger_guard_status_interface import (
    LedgerGuardStatusInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (
    PostgresSurfaceDeadLetterRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (
    PostgresSurfaceOperationRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.pairing_ledger_interface import (
    PairingLedgerInterface,
)


class PersistenceInterface(Protocol):
    """A read-only bundle of the stores one app is composed over."""

    @property
    def projects(self) -> ProjectRepositoryInterface: ...

    @property
    def jobs(self) -> JobRepositoryInterface: ...

    @property
    def gates(self) -> HumanGateRepositoryInterface: ...

    @property
    def ledger(self) -> PostgresLedgerRepositoryInterface: ...

    @property
    def design_ledger(self) -> DesignLedgerInterface: ...

    @property
    def build_ledger(self) -> BuildLedgerInterface: ...

    @property
    def review_ledger(self) -> PhaseLedgerInterface: ...

    @property
    def deploy_review_ledger(self) -> PhaseLedgerInterface: ...

    @property
    def ledger_search(self) -> LedgerSearchInterface: ...

    @property
    def orm(self) -> PostgresOrmInterface: ...

    @property
    def engine_health_repo(self) -> EngineHealthRepositoryInterface: ...

    @property
    def rotation_cursors(self) -> RotationCursorRepositoryInterface: ...

    @property
    def handoffs(self) -> HandoffStoreInterface: ...

    @property
    def integration_lock(self) -> IntegrationLockInterface: ...

    @property
    def wakeup(self) -> JobWakeupOpenerInterface: ...

    @property
    def gate_notice_store(self) -> GateNoticeStoreInterface: ...

    @property
    def job_failures(self) -> JobFailureHistoryInterface: ...

    @property
    def job_priorities(self) -> JobPriorityStoreInterface: ...

    @property
    def budgets(self) -> ProjectBudgetStoreInterface: ...

    @property
    def abandonments(self) -> ProjectAbandonmentStoreInterface: ...

    @property
    def settings_store(self) -> ProjectConfigStoreInterface: ...

    @property
    def design_skips(self) -> DesignSkipStoreInterface: ...

    @property
    def deployment_starts(self) -> DeploymentStartStoreInterface: ...

    @property
    def ultra_controls(self) -> UltraControlStoreInterface: ...

    @property
    def queue_reap_store(self) -> QueueReapStoreInterface: ...

    @property
    def engine_dispatch_store(self) -> EngineDispatchStorePortInterface: ...

    @property
    def failover_store(self) -> FailoverEventStoreInterface: ...

    @property
    def pairing_ledger(self) -> PairingLedgerInterface: ...

    @property
    def acp_session_repository(self) -> AcpSessionRepositoryInterface: ...

    @property
    def web_audit(self) -> WebAuditPortInterface: ...

    @property
    def ledger_guard(self) -> LedgerGuardStatusInterface: ...

    @property
    def ledger_segments(self) -> LedgerSegmentStoreInterface: ...

    @property
    def surface_operations(self) -> PostgresSurfaceOperationRepositoryInterface: ...

    @property
    def surface_dead_letters(self) -> PostgresSurfaceDeadLetterRepositoryInterface: ...
