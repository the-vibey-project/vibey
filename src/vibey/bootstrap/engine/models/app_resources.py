# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.acp_session_repository_interface import (
    AcpSessionRepositoryInterface,
)
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.build_replan_interface import (
    BuildReplanInterface,
)
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.conductor_preflight_interface import (
    ConductorPreflightInterface,
)
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.deployment_start_store_interface import (
    DeploymentStartStoreInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_skip_service_interface import (
    DesignSkipServiceInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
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
from vibey.application.engine.services.interfaces.handoff_store_interface import (
    HandoffStoreInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.integration_lock_interface import (
    IntegrationLockInterface,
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
from vibey.application.engine.services.interfaces.ledger_rotation_sweep_interface import (
    LedgerRotationSweepInterface,
)
from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_abandonment_interface import (
    ProjectAbandonmentInterface,
)
from vibey.application.engine.services.interfaces.project_budget_service_interface import (
    ProjectBudgetServiceInterface,
)
from vibey.application.engine.services.interfaces.project_config_refresh_interface import (
    ProjectConfigRefreshInterface,
)
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.application.engine.services.interfaces.queue_consumer_control_interface import (
    QueueConsumerControlInterface,
)
from vibey.application.engine.services.interfaces.queue_priority_service_interface import (
    QueuePriorityServiceInterface,
)
from vibey.application.engine.services.interfaces.queue_reaper_interface import QueueReaperInterface
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.application.engine.services.interfaces.ultra_control_service_interface import (
    UltraControlServiceInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.interfaces.web_audit_port_interface import (
    WebAuditPortInterface,
)
from vibey.application.engine.services.rotation_handoff_service import RotationHandoffService
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)
from vibey.domain.engine.models.corpus_config import CorpusConfig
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
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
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
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.pairing_ledger_interface import (
    PairingLedgerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer


@dataclass(frozen=True, slots=True)
class AppResources:
    projects: ProjectRepositoryInterface
    jobs: JobRepositoryInterface
    gates: HumanGateRepositoryInterface
    ledger: PostgresLedgerRepositoryInterface
    design_ledger: DesignLedgerInterface
    design_specs: DesignSpecRepositoryInterface
    visual_inventories: VisualInventoryRepositoryInterface
    # Phase-specific ledger adapters over the one append-only event log.
    build_ledger: BuildLedgerInterface
    review_ledger: PhaseLedgerInterface
    deploy_review_ledger: PhaseLedgerInterface
    # Rotation infrastructure (Phase E1)
    engine_health_repo: EngineHealthRepositoryInterface
    rotation_cursors: RotationCursorRepositoryInterface
    engine_health_service: EngineHealthService
    conductor_preflight: ConductorPreflightInterface
    engine_selector: EngineSelector
    rotation_handoff: RotationHandoffService
    engine_adapters: Mapping[EngineId, EngineAdapterInterface]
    handoffs: HandoffStoreInterface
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
    project_config_refresh: ProjectConfigRefreshInterface
    build_replan: BuildReplanInterface
    # Leaving DESIGN unfinished for BUILD (`vibey design skip`).
    design_skip: DesignSkipServiceInterface
    # A person sending a new or finished project to deployment (`vibey deploy start`).
    deployment_starts: DeploymentStartStoreInterface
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
    # Queues the next old ledger window of a project that declared `[ledger] standard_n`.
    ledger_rotation: LedgerRotationSweepInterface
    # `[queue.defect]` as resolved, like `[queue.reap]`: from ./vibey.toml, or the
    # environment alone in a pod with none.
    queue_defect: QueueDefectConfig
    # Opens and closes the job-ready wakeup `vibey worker` waits on, so the CLI names no backend.
    wakeup: JobWakeupOpenerInterface
    # Search over the ledger (`vibey ledger search`, the hub).
    ledger_search: LedgerSearchInterface
    orm: PostgresOrmInterface
    # The hub's own stores: paired devices, ACP sessions and what its web tools fetched.
    pairing_ledger: PairingLedgerInterface
    acp_session_repository: AcpSessionRepositoryInterface
    web_audit: WebAuditPortInterface
    # The surface lanes' records (ADR-0047): what each operation came to, and what was parked.
    surface_operations: PostgresSurfaceOperationRepositoryInterface
    surface_dead_letters: PostgresSurfaceDeadLetterRepositoryInterface
    queue_consumer: QueueConsumerControlInterface
    integration_lock: IntegrationLockInterface | None = None
    # Service mode's one caller of the loop bus (ADR-0046), and `[engines] invocation` as
    # resolved. No client in subprocess mode, or in service mode with no broker URL.
    loop_client: LoopClientInterface | None = None
    engine_invocation: EngineInvocationSettings = field(default_factory=EngineInvocationSettings)
    # Whether the role this process connects as could rewrite the ledger (ADR-0055).
    # `vibey worker` logs it at every start when it could; `vibey doctor` fails on it.
    ledger_guard: LedgerGuardStatusInterface | None = None
    # Measurements join the ledger (8.g): a scoped one its project's, any other the fleet
    # ledger project that `[measure] fleet_project_id` names. None -- a resources object
    # built without a database -- measures nothing.
    measurements: MeasurementPortInterface | None = None
    measure: MeasureConfig = field(default_factory=MeasureConfig)
    # What `vibey worker` samples every `measure.sample_seconds`; later lanes add sources.
    measurement_sources: tuple[MeasurementSourceInterface, ...] = ()
    # `[design.research]` as resolved, like `[queue.defect]`: what a research job does when
    # its provider can obtain no evidence -- park for a person (the default) or record the
    # topic as not researched.
    design_research: DesignResearchConfig = field(default_factory=DesignResearchConfig)
    # `[design.corpus]` (ADR-0141): whether DESIGN research records a shadow packet from the
    # local corpus. Off unless declared.
    design_corpus: CorpusConfig = field(default_factory=CorpusConfig)
    # What routes every engine's pytest to the test harness (ADR-0045 section 10), read once
    # from `[test_harness]` and the environment; empty when `route_engines` is off.
    harness_routing: Mapping[str, str] = field(default_factory=dict)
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
    # The sealed ledger segments `vibey ledger tiers|archive|verify` reads (vibey#114).
    ledger_segments: LedgerSegmentStoreInterface = field(kw_only=True)
    # Whether `blob` reaches a real backend: an in-memory one must never pass for an archive.
    blob_durable: bool = False
    # The surface lanes (ADR-0047): the one client of this process, None while the surfaces
    # are reached directly, and who its calls are made for.
    surface_client: SurfaceLaneClientInterface | None = None
    surface_caller: SurfaceCallerScopeInterface | None = None
