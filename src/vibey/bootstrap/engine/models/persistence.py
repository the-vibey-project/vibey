# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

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


@dataclass(frozen=True, slots=True)
class Persistence:
    """Everything durable one app is composed over, each store typed by its port. A
    `ResourcesFactoryInterface` makes one; `build_app` never asks which backend it is."""

    projects: ProjectRepositoryInterface
    jobs: JobRepositoryInterface
    gates: HumanGateRepositoryInterface
    ledger: PostgresLedgerRepositoryInterface
    design_ledger: DesignLedgerInterface
    build_ledger: BuildLedgerInterface
    review_ledger: PhaseLedgerInterface
    deploy_review_ledger: PhaseLedgerInterface
    ledger_search: LedgerSearchInterface
    orm: PostgresOrmInterface
    engine_health_repo: EngineHealthRepositoryInterface
    rotation_cursors: RotationCursorRepositoryInterface
    handoffs: HandoffStoreInterface
    integration_lock: IntegrationLockInterface
    wakeup: JobWakeupOpenerInterface
    gate_notice_store: GateNoticeStoreInterface
    job_failures: JobFailureHistoryInterface
    job_priorities: JobPriorityStoreInterface
    budgets: ProjectBudgetStoreInterface
    abandonments: ProjectAbandonmentStoreInterface
    settings_store: ProjectConfigStoreInterface
    design_skips: DesignSkipStoreInterface
    deployment_starts: DeploymentStartStoreInterface
    ultra_controls: UltraControlStoreInterface
    queue_reap_store: QueueReapStoreInterface
    engine_dispatch_store: EngineDispatchStorePortInterface
    failover_store: FailoverEventStoreInterface
    pairing_ledger: PairingLedgerInterface
    acp_session_repository: AcpSessionRepositoryInterface
    web_audit: WebAuditPortInterface
    ledger_guard: LedgerGuardStatusInterface
    ledger_segments: LedgerSegmentStoreInterface
    surface_operations: PostgresSurfaceOperationRepositoryInterface
    surface_dead_letters: PostgresSurfaceDeadLetterRepositoryInterface
