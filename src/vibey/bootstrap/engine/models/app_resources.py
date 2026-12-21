# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.conductor_preflight_interface import (
    ConductorPreflightInterface,
)
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.engine_dispatch_store_port_interface import (
    EngineDispatchStorePortInterface,
)
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.gate_answer_service_interface import (
    GateAnswerServiceInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)
from vibey.application.engine.services.interfaces.gate_reminder_interface import (
    GateReminderInterface,
)
from vibey.application.engine.services.interfaces.gate_timeout_sweep_interface import (
    GateTimeoutSweepInterface,
)
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.job_failure_history_interface import (
    JobFailureHistoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.project_abandonment_interface import (
    ProjectAbandonmentInterface,
)
from vibey.application.engine.services.interfaces.project_budget_service_interface import (
    ProjectBudgetServiceInterface,
)
from vibey.application.engine.services.interfaces.queue_priority_service_interface import (
    QueuePriorityServiceInterface,
)
from vibey.application.engine.services.interfaces.queue_reaper_interface import QueueReaperInterface
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.application.engine.services.interfaces.ultra_control_service_interface import (
    UltraControlServiceInterface,
)
from vibey.application.engine.services.rotation_handoff_service import RotationHandoffService
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)
from vibey.domain.engine.models.design_research_config import (
    DesignResearchConfig,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.queue_defect_config import (
    QueueDefectConfig,
)
from vibey.domain.engine.services.interfaces.queue_reap_config_interface import (
    QueueReapConfigInterface,
)
from vibey.infrastructure.engine.repositories.file_design_spec_repository import (
    FileDesignSpecRepository,
)
from vibey.infrastructure.engine.repositories.file_visual_inventory_repository import (
    FileVisualInventoryRepository,
)
from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus
from vibey.infrastructure.engine.repositories.postgres_advisory_lock import PostgresAdvisoryLock
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.repositories.postgres_design_ledger import PostgresDesignLedger
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer


@dataclass(frozen=True, slots=True)
class AppResources:
    projects: PostgresProjectRepository
    jobs: JobRepositoryInterface
    gates: PostgresHumanGateRepository
    ledger: PostgresLedgerRepository
    design_ledger: PostgresDesignLedger
    design_specs: FileDesignSpecRepository
    visual_inventories: FileVisualInventoryRepository
    # Phase-specific ledger adapters over the one append-only event log.
    build_ledger: PostgresBuildLedger
    review_ledger: PostgresReviewLedger
    deploy_review_ledger: PostgresReviewLedger
    # Rotation infrastructure (Phase E1)
    engine_health_repo: PostgresEngineHealthRepository
    rotation_cursors: PostgresRotationCursorRepository
    engine_health_service: EngineHealthService
    conductor_preflight: ConductorPreflightInterface
    engine_selector: EngineSelector
    rotation_handoff: RotationHandoffService
    engine_adapters: Mapping[EngineId, EngineAdapterInterface]
    handoffs: PostgresHandoffRepository
    clock: ClockInterface
    notifications: NotificationService
    telemetry_tracer: TelemetryTracer
    telemetry_metrics: TelemetryMetrics
    tracker: IssueTrackerPortInterface
    docs: DocsPortInterface
    secrets: SecretsPortInterface
    files: FilesPortInterface
    email: EmailPortInterface
    sms: SmsPortInterface
    messaging: MessagingPortInterface
    config_store: ConfigStorePortInterface
    cache: CachePortInterface
    bus: BusPortInterface
    blob: BlobPortInterface
    siem: SiemPortInterface
    # Queue priority (ADR-0054). Only the service: the store it wraps is built here and
    # handed to nothing else, so no entry point can reorder the queue past the grant.
    queue_priority: QueuePriorityServiceInterface
    # The queue reaper (ADR-0056): the worker's idle loop runs it when due, and
    # `vibey queue reap` on demand.
    queue_reaper: QueueReaperInterface
    # Project budgets (`vibey budget`). Only the service: the store that writes a
    # project's caps and their ledger events is built here and handed to nothing else.
    project_budgets: ProjectBudgetServiceInterface
    # Abandoning a project (`vibey abandon`). Only the service: the store that moves a
    # project into abandoned with everything it stops is built here and handed to nothing
    # else.
    project_abandonment: ProjectAbandonmentInterface
    ultra: UltraControlServiceInterface
    # Answering gates (`vibey answer`, the operator). The service names who answered and
    # which request; the repository answers each gate once and records it on the ledger.
    gate_answers: GateAnswerServiceInterface
    # `[queue.reap]` as resolved: the reaper's thresholds and which broker queues are
    # vibey's -- the dead-letter handler replays only into those.
    queue_reap: QueueReapConfigInterface
    # Gate notices and defect triage. Each worker records its gates' notices and its jobs'
    # failures through these; the reminder sweep runs from the worker's idle loop and from
    # `vibey gates --remind`.
    gate_notice_store: GateNoticeStoreInterface
    job_failures: JobFailureHistoryInterface
    gate_reminder: GateReminderInterface
    # Resolves a waiting gate to its default only where the project declared that kind may
    # (`[human_gates] timeout_defaults`, 12.d); runs beside the reminder sweep.
    gate_timeouts: GateTimeoutSweepInterface
    # `[queue.defect]` as resolved, like `[queue.reap]`: from ./vibey.toml, or the
    # environment alone in a pod with none.
    queue_defect: QueueDefectConfig
    # Opens and closes the job-ready wakeup `vibey worker` waits on, so the CLI names no backend.
    wakeup: JobWakeupOpenerInterface
    integration_lock: PostgresAdvisoryLock | None = None
    # Whether the role this process connects as could rewrite the ledger (ADR-0055).
    # `vibey worker` logs it at every start when it could; `vibey doctor` fails on it.
    ledger_guard: LedgerGuardStatus | None = None
    # `[design.research]` as resolved, like `[queue.defect]`: what a research job does when
    # its provider can obtain no evidence -- park for a person (the default) or record the
    # topic as not researched.
    design_research: DesignResearchConfig = field(default_factory=DesignResearchConfig)
    # Hybrid engine dispatch (ADR-0079): the slots in use, the daily paid-overflow cap and
    # `auto`'s measurements, all from the queue and the ledger. None -- a resources object
    # built without a database -- is today's selection.
    engine_dispatch_store: EngineDispatchStorePortInterface | None = None
    # Engine failover (ADR-0070): the store that appends its three trusted kinds. None -- a
    # resources object built without a database -- composes no failover.
    failover_store: FailoverEventStoreInterface | None = None
    # The OTLP exporter (`[telemetry.otlp]`): None unless the table and `[telemetry] enabled`
    # are both on and its package is installed. `build_app` flushes it on exit.
    telemetry_exporter: TelemetryExporterInterface | None = None
