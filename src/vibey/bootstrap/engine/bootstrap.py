# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Composition root: the only module that wires concrete adapters to ports."""

import asyncio
import functools
import importlib.metadata
import logging
import os
import platform
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final
from uuid import uuid4

import asyncpg
import httpx
from platformdirs import user_cache_path, user_config_path, user_state_path

from vibey import __version__
from vibey.application.engine.acp.acp_agent import AcpAgent
from vibey.application.engine.acp.acp_bootstrap import AcpBootstrap
from vibey.application.engine.acp.acp_gate_prompter import AcpGatePrompter
from vibey.application.engine.acp.acp_journaling_channel import AcpJournalingChannel
from vibey.application.engine.acp.acp_keep_alive import AcpKeepAlive
from vibey.application.engine.acp.acp_live_feed import AcpLiveFeed
from vibey.application.engine.acp.acp_prompt_turn import AcpPromptTurn
from vibey.application.engine.acp.acp_searxng_step import AcpSearxngStep
from vibey.application.engine.acp.acp_session_journal import AcpSessionJournal
from vibey.application.engine.acp.doctor_checks import DoctorChecks
from vibey.application.engine.acp.interfaces.acp_agent_interface import AcpAgentInterface
from vibey.application.engine.acp.interfaces.acp_bootstrap_interface import AcpBootstrapInterface
from vibey.application.engine.acp.interfaces.acp_keep_alive_interface import AcpKeepAliveInterface
from vibey.application.engine.acp.interfaces.acp_prompt_turn_interface import AcpPromptTurnInterface
from vibey.application.engine.acp.interfaces.bootstrap_lock_interface import BootstrapLockInterface
from vibey.application.engine.acp.interfaces.client_channel_interface import ClientChannelInterface
from vibey.application.engine.acp.interfaces.doctor_probe_interface import DoctorProbeInterface
from vibey.application.engine.acp.interfaces.host_connector_interface import HostConnectorInterface
from vibey.application.engine.acp.interfaces.postgres_installer_interface import (
    PostgresInstallerInterface,
)
from vibey.application.engine.acp.interfaces.searxng_provisioner_interface import (
    SearxngProvisionerInterface,
)
from vibey.application.engine.acp.interfaces.service_loader_interface import ServiceLoaderInterface
from vibey.application.engine.acp.interfaces.service_units_interface import ServiceUnitsInterface
from vibey.application.engine.budget_source import LedgerBudgetSource
from vibey.application.engine.build_decompose_handler import BuildDecomposeHandler
from vibey.application.engine.build_dependency_wait import DeferringHandler, DependencyWait
from vibey.application.engine.build_implement_handler import BuildImplementHandler
from vibey.application.engine.build_integrate_handler import BuildIntegrateHandler
from vibey.application.engine.build_verify_handler import (
    BuildVerifyHandler,
    VerifyIndependencePolicy,
    VerifyRepairPolicy,
)
from vibey.application.engine.bus_dead_letter_handler import (
    BUS_DEAD_LETTER_KIND,
    BusDeadLetterHandler,
)
from vibey.application.engine.defect_triage import DefectTriage
from vibey.application.engine.deploy_acceptance_handler import DeployAcceptanceHandler
from vibey.application.engine.deploy_design_bridge import DeployDesignBridgeHandler
from vibey.application.engine.deploy_design_handler import (
    DeployInterviewHandler,
    DeploySynthesizeHandler,
)
from vibey.application.engine.deploy_execute_handler import DeployExecuteHandler
from vibey.application.engine.deploy_review_handler import (
    DeployReviewDemoHandler,
    DeployReviewTriageHandler,
)
from vibey.application.engine.deploy_review_routing import DeployReviewRoutingHandler
from vibey.application.engine.design_handler import DesignInterviewHandler
from vibey.application.engine.design_research_handler import DesignResearchHandler
from vibey.application.engine.design_synthesis_handler import (
    DesignSpecHandler,
    DesignSynthesizeHandler,
)
from vibey.application.engine.dto import JobRecord, ProjectRecord
from vibey.application.engine.engine_dispatch_service import EngineDispatchService
from vibey.application.engine.engine_failover import EngineFailoverService
from vibey.application.engine.engine_failover_coordinator import EngineFailoverCoordinator
from vibey.application.engine.engine_failover_guard import EngineFailoverGuard
from vibey.application.engine.engine_failover_prober import EngineFailoverProber
from vibey.application.engine.engine_health_service import EngineHealthService
from vibey.application.engine.engine_selection import (
    RotationRecordingHandler,
    SelectingEngineProvider,
    SpendMeteringLedger,
)
from vibey.application.engine.engine_selector import EngineSelector
from vibey.application.engine.failover_handoff_gate import FailoverHandoffGate
from vibey.application.engine.gate_answer import GateAnswerService
from vibey.application.engine.gate_notices import GateNoticeService, GateReminder
from vibey.application.engine.gate_timeouts import GateTimeoutSweep
from vibey.application.engine.interfaces import (
    AzureClientPort,
    BlobPort,
    BusInspectorPort,
    BusPort,
    CachePort,
    Clock,
    ConductorPreflightInterface,
    ConfigStorePort,
    DesignProvider,
    DocsPort,
    EmailPort,
    EngineAdapter,
    EngineDispatchStorePort,
    FilesPort,
    GateAnswerServiceInterface,
    IssueTrackerPort,
    JobHandler,
    MessagingPort,
    ProjectAbandonmentInterface,
    ProjectBudgetServiceInterface,
    QueuePriorityServiceInterface,
    QueueReaperInterface,
    SecretsPort,
    SiemPort,
    SmsPort,
    VisualInventoryProducer,
    WorkPlanProducer,
)
from vibey.application.engine.interfaces.defect_triage import (
    DefectTriageInterface,
    JobFailureHistory,
)
from vibey.application.engine.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverWiring,
)
from vibey.application.engine.interfaces.failover import FailoverEventStore
from vibey.application.engine.interfaces.gate_notices import (
    GateNoticeServiceInterface,
    GateNoticeStore,
    GateReminderInterface,
)
from vibey.application.engine.interfaces.gate_timeouts import GateTimeoutSweepInterface
from vibey.application.engine.interfaces.gates import HumanGateRepository
from vibey.application.engine.interfaces.input_store_interface import InputStoreInterface
from vibey.application.engine.interfaces.ledger import LedgerReader
from vibey.application.engine.interfaces.observability import Logger
from vibey.application.engine.interfaces.queue import JobReadyNotifier, JobRepository
from vibey.application.engine.interfaces.run_inputs_interface import RunInputsInterface
from vibey.application.engine.interfaces.sabbath import SabbathGateInterface
from vibey.application.engine.interfaces.ultra_control import UltraControlServiceInterface
from vibey.application.engine.job_dispatcher import JobDispatcher
from vibey.application.engine.loop_capabilities_service import LoopCapabilitiesService
from vibey.application.engine.loops_bundle_settings import LoopsBundleSettings
from vibey.application.engine.media_handler import (
    GENERATE_KIND as MEDIA_GENERATE_KIND,
)
from vibey.application.engine.media_handler import (
    POLL_KIND as MEDIA_POLL_KIND,
)
from vibey.application.engine.media_handler import (
    PREVIEW_KIND as MEDIA_PREVIEW_KIND,
)
from vibey.application.engine.media_handler import (
    PROMPT_KIND as MEDIA_PROMPT_KIND,
)
from vibey.application.engine.media_handler import (
    REGENERATE_KIND as MEDIA_REGENERATE_KIND,
)
from vibey.application.engine.media_handler import (
    REVIEW_KIND as MEDIA_REVIEW_KIND,
)
from vibey.application.engine.media_handler import (
    MediaGenerateHandler,
    MediaPlanFanout,
    MediaPollHandler,
)
from vibey.application.engine.media_review_handler import (
    MediaPreviewHandler,
    MediaPromptHandler,
    MediaRegenerateHandler,
    MediaReviewHandler,
    MediaReviewState,
    VisualSettings,
)
from vibey.application.engine.media_selection import MediaProviderSelector
from vibey.application.engine.preflight import ConductorPreflight
from vibey.application.engine.project_abandonment import ProjectAbandonment
from vibey.application.engine.project_budget import ProjectBudgetService
from vibey.application.engine.queue_priority import QueuePriorityService
from vibey.application.engine.queue_reaper import QueueReaper
from vibey.application.engine.review_collect_handler import ReviewCollectHandler
from vibey.application.engine.review_demo_handler import ReviewDemoHandler
from vibey.application.engine.review_deployment_choice_handler import ReviewDeploymentChoiceHandler
from vibey.application.engine.review_publish_handler import ReviewPublishHandler
from vibey.application.engine.review_triage_handler import ReviewTriageHandler
from vibey.application.engine.rotation_handoff import RotationHandoffService
from vibey.application.engine.rotation_seed import RotationSeedService
from vibey.application.engine.run_inputs_service import RunInputsService
from vibey.application.engine.run_inputs_settings import RunInputsSettingsLoader
from vibey.application.engine.run_web_grants import RunWebGrants
from vibey.application.engine.session_registry_sweep import SessionRegistrySweep
from vibey.application.engine.session_web_principals import SessionWebPrincipals
from vibey.application.engine.ultra_control import UltraControlService
from vibey.application.engine.visual_asset_evidence import VisualAssetEvidence
from vibey.application.engine.visual_handler import VisualInventoryHandler, VisualPlanHandler
from vibey.application.engine.visual_route_back import VisualRouteBack
from vibey.application.engine.web_connector import WebConnector
from vibey.application.engine.wind_down import WindDownOrchestrator
from vibey.application.engine.worker import WorkerLoop
from vibey.bootstrap.engine.bootstrap_interface import (
    ConnectingJobReadyNotifierInterface,
    EngineFailoverSeamsInterface,
    JobWakeupOpenerInterface,
    WorkerGateSeamsInterface,
)
from vibey.bootstrap.skills.package_facade import marketplace_root
from vibey.capabilities.runners.interfaces.resolver_interface import (
    CapabilityResolverInterface,
)
from vibey.capabilities.runners.interfaces.sidecar_lock_interface import (
    SidecarLockInterface,
)
from vibey.capabilities.runners.manifest import MANIFEST_PATH as LOOPS_MANIFEST
from vibey.capabilities.runners.resolver import CapabilityResolver
from vibey.capabilities.runners.sidecar_lock import SidecarLock
from vibey.capabilities.runners.snapshot_document_store import SnapshotDocumentStore
from vibey.domain.engine.acp.gate_permission import GatePermissionMapper
from vibey.domain.engine.acp.modes import AcpModes
from vibey.domain.engine.acp.session_replay import SESSION_REPLAY
from vibey.domain.engine.acp.settings import AcpSettings
from vibey.domain.engine.acp.update_mapper import AcpUpdateMapper
from vibey.domain.engine.config import (
    DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    BuildConfig,
    ConfigError,
    DesignResearchConfig,
    NotificationsConfig,
    OtlpConfig,
    QueueDefectConfig,
    TelemetryConfig,
    VibeyConfig,
    parse_otlp_config,
)
from vibey.domain.engine.engine import ENGINE_ID_PARSER, PAID_DEFAULT_ENGINE, EngineId
from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.host_tools import HOST_TOOL_CATALOG
from vibey.domain.engine.hub_chat import HUB_CHAT
from vibey.domain.engine.interfaces.config_interface import (
    DesignResearchConfigInterface,
    QueueDefectConfigInterface,
    QueueReapConfigInterface,
)
from vibey.domain.engine.phase import Phase
from vibey.domain.engine.run_input import InputStoreLocation, RunInputsSettings
from vibey.domain.engine.slicing import AutoSlicer
from vibey.domain.engine.supervisor import SEARXNG, SupervisorPlanner
from vibey.domain.engine.worktree import WorktreeNaming
from vibey.infrastructure.engine.acp.acp_command_runner import AcpCommandRunner
from vibey.infrastructure.engine.acp.acp_hub_client import AcpHubClient
from vibey.infrastructure.engine.acp.acp_postgres_installer import AcpPostgresInstaller
from vibey.infrastructure.engine.acp.acp_service_units import AcpServiceUnits
from vibey.infrastructure.engine.acp.bootstrap_lock import BootstrapLock
from vibey.infrastructure.engine.acp.folder_case import FOLDER_CASE
from vibey.infrastructure.engine.acp.host_connector import HostConnector
from vibey.infrastructure.engine.acp.hub_start_router import HubStartRouter
from vibey.infrastructure.engine.acp.service_loader import ServiceLoader
from vibey.infrastructure.engine.acp.service_manager_runner import ServiceManagerRunner
from vibey.infrastructure.engine.azure.adapter import InMemoryAzureClientAdapter
from vibey.infrastructure.engine.blob.s3_request_signer import S3RequestSigner
from vibey.infrastructure.engine.build.automated_review_runner import (
    SubprocessAutomatedReviewRunner,
)
from vibey.infrastructure.engine.build.checkout import ProjectCheckoutLocator
from vibey.infrastructure.engine.build.gate_runner import SubprocessGateRunner
from vibey.infrastructure.engine.config_loader import (
    ENGINE_DISPATCH_CONFIG,
    ENVIRONMENT_CONFIG,
    QUEUE_CONFIG,
)
from vibey.infrastructure.engine.container.isolation import ContainerIsolation
from vibey.infrastructure.engine.db.advisory_lock import PostgresAdvisoryLock
from vibey.infrastructure.engine.db.build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.db.database_setup import SchemaPreparer
from vibey.infrastructure.engine.db.design_ledger import PostgresDesignLedger
from vibey.infrastructure.engine.db.design_spec_repository import FileDesignSpecRepository
from vibey.infrastructure.engine.db.engine_dispatch_store import PostgresEngineDispatchStore
from vibey.infrastructure.engine.db.engine_health_repository import PostgresEngineHealthRepository
from vibey.infrastructure.engine.db.failover_store import PostgresFailoverStore
from vibey.infrastructure.engine.db.gate_notice_store import PostgresGateNoticeStore
from vibey.infrastructure.engine.db.handoff_repository import PostgresHandoffRepository
from vibey.infrastructure.engine.db.human_gate_repository import PostgresHumanGateRepository
from vibey.infrastructure.engine.db.interfaces import MigratorInterface, SchemaPreparerInterface
from vibey.infrastructure.engine.db.job_failure_history import PostgresJobFailureHistory
from vibey.infrastructure.engine.db.job_priority_repository import PostgresJobPriorityStore
from vibey.infrastructure.engine.db.job_repository import PostgresJobRepository
from vibey.infrastructure.engine.db.ledger_guard import (
    DatabaseEndpoints,
    LedgerGuardInspector,
    LedgerGuardStatus,
)
from vibey.infrastructure.engine.db.ledger_repository import PostgresLedgerRepository
from vibey.infrastructure.engine.db.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.db.migrator import PostgresMigrator
from vibey.infrastructure.engine.db.project_abandonment_store import PostgresProjectAbandonmentStore
from vibey.infrastructure.engine.db.project_budget_store import PostgresProjectBudgetStore
from vibey.infrastructure.engine.db.project_repository import PostgresProjectRepository
from vibey.infrastructure.engine.db.queue_reap_store import PostgresQueueReapStore
from vibey.infrastructure.engine.db.review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.db.rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)
from vibey.infrastructure.engine.db.ultra_control_store import PostgresUltraControlStore
from vibey.infrastructure.engine.db.visual_inventory_repository import FileVisualInventoryRepository
from vibey.infrastructure.engine.deploy.state_repository import FileDeploymentStateRepository
from vibey.infrastructure.engine.docs.bookstack import BookStackDocsAdapter
from vibey.infrastructure.engine.docs.in_memory import InMemoryDocs
from vibey.infrastructure.engine.driver.probe_directory import ProbeDirectory
from vibey.infrastructure.engine.driver.processes import SubprocessPort
from vibey.infrastructure.engine.driver.settings_loader import FailoverSettingsLoader
from vibey.infrastructure.engine.driver.timer_units import TimerUnitRenderer
from vibey.infrastructure.engine.email.forward_email import ForwardEmailAdapter
from vibey.infrastructure.engine.email.in_memory import InMemoryEmail
from vibey.infrastructure.engine.engines.descriptors import BY_ENGINE_ID, DEFAULT_DESCRIPTORS
from vibey.infrastructure.engine.engines.engine_environment import EngineEnvironmentPolicy
from vibey.infrastructure.engine.engines.local_engines import (
    LocalEndpointEnvironment,
    LocalEngineSettings,
)
from vibey.infrastructure.engine.engines.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.files.in_memory import InMemoryFiles
from vibey.infrastructure.engine.files.nextcloud import NextcloudFilesAdapter
from vibey.infrastructure.engine.git.checkpoint import GitCheckpoint
from vibey.infrastructure.engine.git.integration_branch import IntegrationBranch
from vibey.infrastructure.engine.git.worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.hub.running_hub import RunningHub
from vibey.infrastructure.engine.hub.session_registry import SessionRegistry
from vibey.infrastructure.engine.hub.session_token_source import SecretsSessionTokenSource
from vibey.infrastructure.engine.hub.session_token_store import SessionTokenStore
from vibey.infrastructure.engine.hub.settings import HUB_SETTINGS, HubSettings
from vibey.infrastructure.engine.inputs.hash_addressed_input_store import HashAddressedInputStore
from vibey.infrastructure.engine.inputs.lazy_input_store import LazyInputStore
from vibey.infrastructure.engine.inputs.no_follow_files import NoFollowFiles
from vibey.infrastructure.engine.inputs.run_input_ledger import PostgresRunInputLedger
from vibey.infrastructure.engine.inputs.seaweedfs_input_store import SeaweedFsInputStore
from vibey.infrastructure.engine.interfaces.otel_interface import TelemetryExporterInterface
from vibey.infrastructure.engine.ledger.guarded_ledger_writer import GuardedLedgerWriter
from vibey.infrastructure.engine.logging import StructlogAppLogger
from vibey.infrastructure.engine.loops.git_marketplace_fetcher import GitMarketplaceFetcher
from vibey.infrastructure.engine.loops.interfaces.marketplace_store_interface import (
    MarketplaceStoreInterface,
)
from vibey.infrastructure.engine.loops.local_marketplace_copier import LocalMarketplaceCopier
from vibey.infrastructure.engine.loops.marketplace_store import MarketplaceStore
from vibey.infrastructure.engine.loops.snapshot_pruner import SnapshotPruner
from vibey.infrastructure.engine.mcp.host_installer import HostInstaller
from vibey.infrastructure.engine.mcp.hub_gateway import HubGateway, default_hub_starter
from vibey.infrastructure.engine.mcp.hub_start_policy import BoundedHubStarter
from vibey.infrastructure.engine.mcp.interfaces.hub_gateway_interface import HubGatewayInterface
from vibey.infrastructure.engine.media.catalog import ConfiguredMediaCatalog
from vibey.infrastructure.engine.media.http_provider import UrllibMediaTransport
from vibey.infrastructure.engine.media.spend import LedgerMediaSpendRecorder
from vibey.infrastructure.engine.media.stores import (
    FileMediaAssetStore,
    FileMediaCursorStore,
    FileMediaPromptStore,
    FileMediaReviewStore,
)
from vibey.infrastructure.engine.messaging.in_memory import InMemoryMessaging
from vibey.infrastructure.engine.messaging.matrix import MatrixMessagingAdapter
from vibey.infrastructure.engine.notify import NotificationService
from vibey.infrastructure.engine.otel import TelemetryMetrics, TelemetryTracer
from vibey.infrastructure.engine.otlp_exporter_factory import (
    OtlpExporterFactory,
    OtlpUnavailableError,
)
from vibey.infrastructure.engine.postgres import POSTGRES_MIN_MAJOR, parse_postgres_server_version
from vibey.infrastructure.engine.preflight_feasibility import VibeyGhFeasibilityAdapter
from vibey.infrastructure.engine.process.child_environment import (
    SYSTEM_ENVIRONMENT,
    ChildEnvironment,
)
from vibey.infrastructure.engine.provision.agent_surface import AgentSurfaceProvisioner
from vibey.infrastructure.engine.publish.github import GitHubPublisher
from vibey.infrastructure.engine.queue_priority_grant import (
    ProcessCaller,
    ProjectPriorityGrantReader,
)
from vibey.infrastructure.engine.review_artifact_writer import FileReviewArtifactWriter
from vibey.infrastructure.engine.searxng.container_runtime import (
    CONTAINER_VARIABLES,
    ContainerRuntime,
)
from vibey.infrastructure.engine.searxng.interfaces.searxng_serve_interface import (
    SearxngServeInterface,
)
from vibey.infrastructure.engine.searxng.searxng_files import SearxngFiles
from vibey.infrastructure.engine.searxng.searxng_provisioner import SearxngProvisioner
from vibey.infrastructure.engine.searxng.searxng_serve import SearxngServe
from vibey.infrastructure.engine.secrets.in_memory import InMemorySecrets
from vibey.infrastructure.engine.secrets.openbao import OpenBaoSecretsAdapter
from vibey.infrastructure.engine.skills_context import compiler_from_config
from vibey.infrastructure.engine.sms.in_memory import InMemorySms
from vibey.infrastructure.engine.sms.kannel import KannelSmsAdapter
from vibey.infrastructure.engine.supervisor import (
    LAUNCHD,
    SYSTEMD,
    SupervisorHost,
    SupervisorSettingsLoader,
)
from vibey.infrastructure.engine.supervisor_installer import SupervisorInstaller
from vibey.infrastructure.engine.tracker.in_memory import InMemoryTracker
from vibey.infrastructure.engine.tracker.plane import PlaneTrackerAdapter
from vibey.infrastructure.engine.trusted_table_reader import TomlTrustedTableReader
from vibey.infrastructure.engine.trusted_table_writer import TomlTrustedTableWriter
from vibey.infrastructure.engine.user_config_folder import UserConfigFolder
from vibey.infrastructure.engine.user_state_folder import UserStateFolder
from vibey.infrastructure.runners.vibey_command import VIBEY_COMMAND

_LOG = logging.getLogger(__name__)


# The worker's job-ready wakeup, built here so the composition root is the only place that
# knows which queue backend runs (ADR-0044).
class JobWakeupOpener:
    def __init__(
        self,
        dsn: str,
        *,
        notifier_factory: Callable[[str], ConnectingJobReadyNotifierInterface] | None = None,
    ) -> None:
        self._dsn = dsn
        self._notifier_factory = notifier_factory

    async def open(self) -> JobReadyNotifier:
        if self._notifier_factory is not None:
            notifier = self._notifier_factory(self._dsn)
        else:
            notifier = self._default_notifier(self._dsn)
        await notifier.connect()
        return notifier

    async def close(self, notifier: JobReadyNotifier) -> None:
        close = getattr(notifier, "close", None)
        if callable(close):
            await close()

    def _default_notifier(self, dsn: str) -> ConnectingJobReadyNotifierInterface:
        """Transitional: resolved at call time only so the CLI tests that still patch this
        class keep working until `fakes-job-wakeup` removes them. New code and tests pass
        `notifier_factory`."""
        from vibey.infrastructure.engine.db import notifier as db_notifier

        return db_notifier.PostgresJobReadyNotifier(dsn)


@dataclass(frozen=True, slots=True)
class AppResources:
    projects: PostgresProjectRepository
    jobs: JobRepository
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
    engine_adapters: Mapping[EngineId, EngineAdapter]
    handoffs: PostgresHandoffRepository
    clock: Clock
    notifications: NotificationService
    telemetry_tracer: TelemetryTracer
    telemetry_metrics: TelemetryMetrics
    tracker: IssueTrackerPort
    docs: DocsPort
    secrets: SecretsPort
    files: FilesPort
    email: EmailPort
    sms: SmsPort
    messaging: MessagingPort
    config_store: ConfigStorePort
    cache: CachePort
    bus: BusPort
    blob: BlobPort
    siem: SiemPort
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
    gate_notice_store: GateNoticeStore
    job_failures: JobFailureHistory
    gate_reminder: GateReminderInterface
    # Resolves a waiting gate to its default only where the project declared that kind may
    # (`[human_gates] timeout_defaults`, 12.d); runs beside the reminder sweep.
    gate_timeouts: GateTimeoutSweepInterface
    # `[queue.defect]` as resolved, like `[queue.reap]`: from ./vibey.toml, or the
    # environment alone in a pod with none.
    queue_defect: QueueDefectConfigInterface
    # Opens and closes the job-ready wakeup `vibey worker` waits on, so the CLI names no backend.
    wakeup: JobWakeupOpenerInterface
    integration_lock: PostgresAdvisoryLock | None = None
    # Whether the role this process connects as could rewrite the ledger (ADR-0055).
    # `vibey worker` logs it at every start when it could; `vibey doctor` fails on it.
    ledger_guard: LedgerGuardStatus | None = None
    # `[design.research]` as resolved, like `[queue.defect]`: what a research job does when
    # its provider can obtain no evidence -- park for a person (the default) or record the
    # topic as not researched.
    design_research: DesignResearchConfigInterface = field(default_factory=DesignResearchConfig)
    # Hybrid engine dispatch (ADR-0079): the slots in use, the daily paid-overflow cap and
    # `auto`'s measurements, all from the queue and the ledger. None -- a resources object
    # built without a database -- is today's selection.
    engine_dispatch_store: EngineDispatchStorePort | None = None
    # Engine failover (ADR-0070): the store that appends its three trusted kinds. None -- a
    # resources object built without a database -- composes no failover.
    failover_store: FailoverEventStore | None = None
    # The OTLP exporter (`[telemetry.otlp]`): None unless the table and `[telemetry] enabled`
    # are both on and its package is installed. `build_app` flushes it on exit.
    telemetry_exporter: TelemetryExporterInterface | None = None


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class WorkerGateSeams:
    """The gate-notice service and defect triage one project's worker composes.

    Every worker builder asks this, so a design-only worker announces and records its gates
    exactly as the full one does. The defect threshold is the queue's declared policy
    (`[queue.defect]`, resolved once by `build_app`); a harness with no database gets a
    notice service that sends and says but records nothing, and no triage.
    """

    def compose(
        self, resources: object, logger: Logger
    ) -> tuple[GateNoticeServiceInterface, DefectTriageInterface | None]:
        notices = GateNoticeService(
            sink=getattr(resources, "notifications", None),
            store=getattr(resources, "gate_notice_store", None),
            logger=logger,
        )
        history = getattr(resources, "job_failures", None)
        if history is None:
            return notices, None
        policy: QueueDefectConfigInterface = getattr(resources, "queue_defect", QueueDefectConfig())
        return notices, DefectTriage(
            history=history, logger=logger, threshold=policy.identical_failures
        )


WORKER_GATE_SEAMS: Final[WorkerGateSeamsInterface] = WorkerGateSeams()
"""What every worker builder composes its gate seams through. Stateless."""


class EngineFailoverSeams:
    """The engine failover one project's worker composes (ADR-0070).

    Declared by `bootstrap_interface.EngineFailoverSeamsInterface`. `[failover]` is read
    from the project's own `vibey.toml` -- the file the driver-level failover reads from
    its working directory -- so the two levels of failover answer to one table. It is read
    once, here, at worker build: a malformed table stops the worker before any job runs.
    """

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
        settings = FailoverSettingsLoader().load_layered(operator_config, repo_root / "vibey.toml")
        if store is None or not settings.enabled:
            return EngineFailoverWiring(None, None, None)
        if ENGINE_ID_PARSER.known(settings.target_engine) not in pool:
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
        probeable = frozenset({PAID_DEFAULT_ENGINE})
        return EngineFailoverWiring(
            guard=EngineFailoverGuard(service=service, settings=settings),
            prober=EngineFailoverProber(
                service=service,
                settings=settings,
                gate=gate,
                gates=gates,
                processes=SubprocessPort(environment=ChildEnvironment(SYSTEM_ENVIRONMENT)),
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


ENGINE_FAILOVER_SEAMS: Final[EngineFailoverSeamsInterface] = EngineFailoverSeams()
"""What every full worker composes its engine failover through. Stateless."""


# Module-level rather than a method (ADR-0016's written reason): the two worker builders
# that compose `design.research` are module-level functions themselves, and this is one
# attribute read with the harness fallback `WorkerGateSeams` uses for `queue_defect`.
def _design_research(resources: object) -> DesignResearchConfigInterface:
    """The resolved `[design.research]` policy; a harness without one gets the default."""
    policy: DesignResearchConfigInterface = getattr(
        resources, "design_research", DesignResearchConfig()
    )
    return policy


def build_design_worker(
    *, resources: AppResources, project: ProjectRecord, provider: DesignProvider, owner: str
) -> WorkerLoop:
    """Compose the DESIGN-only worker around one provider.

    The DESIGN handlers are told who to attribute by asking the provider that
    was actually composed (`DesignProvider.engine_id`) rather than naming an
    engine here. The ledger is append-only, so an event that names the wrong
    actor is a correction no one can make: a sovereign run on gptossloop, or a
    scripted run with no engine at all, must not be recorded as claudeloop.
    """
    clock = SystemClock()
    dispatcher = JobDispatcher(
        {
            "design.interview": DesignInterviewHandler(
                ledger=resources.design_ledger,
                jobs=resources.jobs,
                gates=resources.gates,
                questions=provider,
                clock=clock,
                interviewer=provider.engine_id,
                projects=resources.projects,
            ),
            "design.research": DesignResearchHandler(
                ledger=resources.design_ledger,
                researcher=provider,
                clock=clock,
                engine_id=provider.engine_id,
                on_unavailable=_design_research(resources).on_unavailable,
            ),
            "design.synthesize": DesignSynthesizeHandler(
                ledger=resources.design_ledger,
                synthesizer=provider,
                specs=resources.design_specs,
            ),
            "design.spec": DesignSpecHandler(specs=resources.design_specs),
        }
    )
    gate_notices, defects = WORKER_GATE_SEAMS.compose(resources, StructlogAppLogger(owner=owner))
    return WorkerLoop(
        jobs=resources.jobs,
        gates=resources.gates,
        handler=dispatcher,
        owner=owner,
        logger=StructlogAppLogger(owner=owner),
        notifications=getattr(resources, "notifications", None),
        notification_config=project.config,
        tracer=getattr(resources, "telemetry_tracer", None),
        metrics=getattr(resources, "telemetry_metrics", None),
        telemetry_enabled=_telemetry_enabled(project.config),
        gate_notices=gate_notices,
        defects=defects,
    )


def _media_seams(resources: AppResources) -> tuple[MediaPlanFanout, Mapping[str, JobHandler]]:
    """The media-generation seams for the visual stage (plan section 14, ADR-0042).

    Composed from resources the worker already holds, so no second composition root
    and no change to ``AppResources``. Nothing here contacts a provider: the catalog is
    the always-on placeholder plus whatever a project declares under ``[media.providers]``,
    asked for liveness only when an asset is selected. The bearer tokens named by
    ``token_env`` are read from this process's environment at request time, never stored.
    """
    assets = FileMediaAssetStore(resources.projects)
    prompts = FileMediaPromptStore(resources.projects)
    reviews = FileMediaReviewStore(resources.projects)
    catalog = ConfiguredMediaCatalog(transport=UrllibMediaTransport(), environ=os.environ.get)
    clock = SystemClock()
    settings = VisualSettings(resources.projects)
    state = MediaReviewState(assets=assets, reviews=reviews)
    generate = MediaGenerateHandler(
        projects=resources.projects,
        inventories=resources.visual_inventories,
        assets=assets,
        prompts=prompts,
        catalog=catalog,
        selector=MediaProviderSelector(cursors=FileMediaCursorStore(resources.projects)),
        spend=LedgerMediaSpendRecorder(resources.ledger),
        budget=LedgerBudgetSource(resources.ledger, projects=resources.projects),
        gates=resources.gates,
        jobs=resources.jobs,
        clock=clock,
    )
    poll = MediaPollHandler(
        projects=resources.projects,
        assets=assets,
        catalog=catalog,
        jobs=resources.jobs,
        clock=clock,
    )
    prompt = MediaPromptHandler(
        settings=settings,
        inventories=resources.visual_inventories,
        prompts=prompts,
        reviews=reviews,
        jobs=resources.jobs,
    )
    preview = MediaPreviewHandler(
        settings=settings,
        inventories=resources.visual_inventories,
        assets=assets,
        reviews=reviews,
        state=state,
        jobs=resources.jobs,
    )
    review = MediaReviewHandler(
        settings=settings,
        inventories=resources.visual_inventories,
        reviews=reviews,
        state=state,
        gates=resources.gates,
        jobs=resources.jobs,
        route_back=VisualRouteBack(
            projects=resources.projects,
            transitions=resources.projects,
            ledger=resources.design_ledger,
            jobs=resources.jobs,
            clock=clock,
        ),
        ledger=resources.design_ledger,
        clock=clock,
    )
    regenerate = MediaRegenerateHandler(
        settings=settings, assets=assets, reviews=reviews, jobs=resources.jobs
    )
    fanout = MediaPlanFanout(projects=resources.projects, jobs=resources.jobs)
    return fanout, {
        MEDIA_PROMPT_KIND: prompt,
        MEDIA_GENERATE_KIND: generate,
        MEDIA_POLL_KIND: poll,
        MEDIA_PREVIEW_KIND: preview,
        MEDIA_REVIEW_KIND: review,
        MEDIA_REGENERATE_KIND: regenerate,
    }


def visual_asset_evidence(resources: AppResources) -> VisualAssetEvidence:
    """The visual-ready guard's asset evidence: the same stores the review jobs write."""
    return VisualAssetEvidence(
        state=MediaReviewState(
            assets=FileMediaAssetStore(resources.projects),
            reviews=FileMediaReviewStore(resources.projects),
        )
    )


def build_visual_worker(
    *,
    resources: AppResources,
    provider: VisualInventoryProducer,
    owner: str,
    project: ProjectRecord | None = None,
) -> WorkerLoop:
    media_fanout, media_handlers = _media_seams(resources)
    dispatcher = JobDispatcher(
        {
            "visual.inventory": VisualInventoryHandler(
                ledger=resources.design_ledger,
                producer=provider,
                inventories=resources.visual_inventories,
                jobs=resources.jobs,
            ),
            "visual.plan": VisualPlanHandler(
                inventories=resources.visual_inventories, media=media_fanout
            ),
            **media_handlers,
        }
    )
    gate_notices, defects = WORKER_GATE_SEAMS.compose(resources, StructlogAppLogger(owner=owner))
    return WorkerLoop(
        jobs=resources.jobs,
        gates=resources.gates,
        handler=dispatcher,
        owner=owner,
        logger=StructlogAppLogger(owner=owner),
        notifications=getattr(resources, "notifications", None),
        notification_config=project.config if project is not None else None,
        tracer=getattr(resources, "telemetry_tracer", None),
        metrics=getattr(resources, "telemetry_metrics", None),
        telemetry_enabled=_telemetry_enabled(project.config if project is not None else {}),
        gate_notices=gate_notices,
        defects=defects,
    )


@dataclass(frozen=True, slots=True)
class _ClosureFactory:
    """JobHandlerFactory over a construction closure. The closures are
    defined inside build_full_worker, the only place allowed to see every
    concrete class -- keeping per-job construction (and per-job engine
    selection) in the composition root."""

    build: Callable[[JobRecord], Awaitable[JobHandler]]

    async def create(self, job: JobRecord) -> JobHandler:
        return await self.build(job)


_KIND_LEASES: Mapping[str, timedelta] = {
    # Engine-driven jobs run for hours; control-plane jobs for minutes.
    # Everything unlisted gets a 2-minute lease (still >> the heartbeat
    # interval of lease/3, so a healthy worker never loses one).
    "build.implement": timedelta(hours=2),
    "build.verify": timedelta(hours=2),
    "build.decompose": timedelta(minutes=15),
    "build.plan": timedelta(minutes=15),
    "build.integrate": timedelta(minutes=15),
    # A push and a pull request are a handful of network calls, each bounded at three minutes.
    "review.publish": timedelta(minutes=15),
}


def lease_for_kind(kind: str) -> timedelta:
    return _KIND_LEASES.get(kind, timedelta(minutes=2))


def _independent_review_required(config: Mapping[str, object]) -> bool:
    """Whether this project refuses a verify the implementer reviews itself.

    Default False: independence is waived when the pool cannot supply a second
    reviewer, because the measured alternative on a one-engine pool was BUILD
    deferring forever with no park and nothing in the ledger. A project that
    would rather stall than accept a self-review sets
    ``verify.require_independent_review = true`` and gets the strict rule back
    (ADR-0018: the choice belongs to the adopter, not to this file; ADR-0035
    records why the permissive reading is the default).
    """
    verify = config.get("verify")
    return isinstance(verify, Mapping) and verify.get("require_independent_review") is True


DEFAULT_ENGINE_RUN_MINUTES = 240
"""The wall-clock limit on one BUILD engine session, in minutes, when nothing sets one."""

ENGINE_RUN_MINUTES_ENV = "VIBEY_ENGINE_MAX_RUN_MINUTES"

ENGINE_RUN_MINUTES_CEILING = timedelta.max // timedelta(minutes=1) // 2
"""The longest engine run deadline, in minutes, that arithmetic can carry: half of what a
`timedelta` holds, so the sweep's margin added to it cannot overflow either. The arithmetic
limit, not a policy limit -- about 1.4 million years."""


def _engine_dispatch(
    resources: AppResources,
    project: ProjectRecord,
    local_engines: tuple[EngineId, ...],
    adapters: Mapping[EngineId, EngineAdapter],
    allow_list: frozenset[EngineId] | None,
    environ: Mapping[str, str] = os.environ,
) -> EngineDispatchService | None:
    """The project's hybrid engine dispatch (ADR-0079), or None for today's selection.

    None when the resources carry no dispatch store -- a resources object the faked harness
    built without a database. The local engines are the ones this worker can dispatch to:
    switched on, configured, and inside the `--engines` allow-list, exactly the pool the
    provider computes. Module-level, as `_engine_run_deadline` is, for the reason given
    there (ADR-0016's last resort, stated).
    """
    store = getattr(resources, "engine_dispatch_store", None)
    if store is None:
        return None
    pool = frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list
    return EngineDispatchService(
        store=store,
        config=ENGINE_DISPATCH_CONFIG.load(project.config, environ),
        local_engines=tuple(engine for engine in local_engines if engine in pool),
        clock=resources.clock,
        implementation=f"vibey-engine {__version__}",
        logger=StructlogAppLogger(owner="engine-dispatch"),
    )


def _engine_run_deadline(
    config: Mapping[str, object], environ: Mapping[str, str] = os.environ
) -> timedelta:
    """The wall-clock limit on one BUILD engine session (implement or verify).

    A hung session never ended its tail, and the worker's heartbeat kept the job's lease
    alive meanwhile, so the reaper never reclaimed it and nothing said so. Precedence:
    `VIBEY_ENGINE_MAX_RUN_MINUTES`, then the project's `[engines] max_run_minutes`, then
    240. A value that is not a positive whole number is ignored, never read as "no
    limit": there is no way to switch the limit off, only to raise it. A value beyond
    `ENGINE_RUN_MINUTES_CEILING` is read as the ceiling, never ignored (that would silently
    shorten the run) and never passed to `timedelta`, which would raise OverflowError and
    crash the worker; the ceiling is the arithmetic limit, not a policy limit.

    Module-level, as `_independent_review_required` is, because the composition root
    builds its handlers inside closures that only run once a real job is dispatched;
    a named helper keeps every arm reachable from a test (ADR-0016's last resort, stated).
    """
    candidates: list[object] = [environ.get(ENGINE_RUN_MINUTES_ENV)]
    engines = config.get("engines")
    if isinstance(engines, Mapping):
        candidates.append(engines.get("max_run_minutes"))
    for raw in candidates:
        if isinstance(raw, bool):
            continue
        if isinstance(raw, str):
            raw = int(raw.strip()) if raw.strip().isdigit() else None
        if isinstance(raw, int) and raw > 0:
            return timedelta(minutes=min(raw, ENGINE_RUN_MINUTES_CEILING))
    return timedelta(minutes=DEFAULT_ENGINE_RUN_MINUTES)


def longest_engine_run_deadline(
    configs: Iterable[Mapping[str, object]], environ: Mapping[str, str] = os.environ
) -> timedelta:
    """The longest wall-clock limit any BUILD engine session can run to, across `configs`, the
    registered projects' stored configs (SP-LOOPS Phase 4, R10).

    The person's snapshot folder is shared by every project's runs, so the worker's start-up
    sweep must outlast the longest of them. Each config is read by `_engine_run_deadline`, so
    `VIBEY_ENGINE_MAX_RUN_MINUTES` still beats every project's key. A project with no
    `[engines]`, or one registered after the sweep, runs to the default, so the default always
    counts too. No policy bound is applied here, only the arithmetic ceiling
    `_engine_run_deadline` reads every value through: a person who sets a longer deadline gets
    a longer-lived snapshot. Module-level, as `_engine_run_deadline` is, for the reason given
    there (ADR-0016's last resort, stated).
    """
    return max(_engine_run_deadline(config, environ) for config in (*configs, {}))


def _independence_policy(
    config: Mapping[str, object], pool: frozenset[EngineId], clock: Clock
) -> VerifyIndependencePolicy | None:
    """The verify-independence policy this project's config asks for, or None.

    A pool with nobody but the implementer in it verifies its own work and says
    so in the ledger, rather than deferring forever -- unless the project asked
    for the strict rule, in which case no policy is wired and the handler keeps
    failing such a verify (ADR-0035).

    Named rather than inlined at the call site so both arms are reachable from a
    test: the composition root builds its handlers inside closures that only run
    once a real job is dispatched, which would otherwise leave the strict arm
    exercised only by an end-to-end run against a live database.
    """
    if _independent_review_required(config):
        return None
    return VerifyIndependencePolicy(pool=pool, clock=clock)


def qwenloop_enabled(config: Mapping[str, object]) -> bool:
    """Return the resolved qwenloop feature switch for a project.

    The worker and CLI share ``LocalEngineSettings`` for all local engines; this
    compatibility helper keeps the long-standing bootstrap import while delegating
    precedence to that single resolver.
    """
    return LocalEngineSettings(environ=os.environ, config=config).enabled(EngineId.QWENLOOP)


def _trusted_otlp_config(declared: TelemetryConfig) -> OtlpConfig:
    """`[telemetry.otlp]` from the person's own `vibey.toml`, never from a project's.

    Where telemetry goes, and which environment variable's value goes with it, decide where a
    credential is sent, so a checkout (whose `vibey.toml` anyone may have written) is not heard
    on it: the same trust rule as `[web]` and `[hub]` (ADR-0101). A project's file may only turn
    telemetry off, with `[telemetry] enabled = false`, which `build_app` still honours."""
    reader = TomlTrustedTableReader()
    person = acp_user_config()
    if declared.otlp != OtlpConfig() and not reader.same_file(Path("vibey.toml"), person):
        _LOG.warning(
            "ignoring [telemetry.otlp] in this project's vibey.toml: OTLP export is set in "
            "your own %s",
            person,
        )
    try:
        table = reader.read_table(person, "telemetry")
        return parse_otlp_config(dict(table)) if table else OtlpConfig()
    except ConfigError as exc:
        _LOG.warning("OTLP telemetry export is off: %s", exc)
        return OtlpConfig()


def _build_telemetry_exporter(config: TelemetryConfig) -> TelemetryExporterInterface | None:
    """The OTLP exporter the person's `[telemetry.otlp]` declares, or None.

    Fail-open by design: telemetry is a side channel, so an exporter that cannot be built
    (the `vibey-engine[otlp]` extra is missing, a header is malformed) is logged and the
    worker runs on with the in-process record alone."""
    if not config.enabled:
        return None
    otlp = _trusted_otlp_config(config)
    if not otlp.enabled:
        return None
    try:
        return OtlpExporterFactory().create(otlp, os.environ)
    except OtlpUnavailableError as exc:
        _LOG.warning("OTLP telemetry export is off: %s", exc)
        return None


def _telemetry_enabled(config: Mapping[str, object]) -> bool:
    """Resolve the project-level telemetry switch without importing infra config."""
    raw = config.get("telemetry")
    return not isinstance(raw, Mapping) or raw.get("enabled", True) is True


def build_full_worker(
    *,
    resources: AppResources,
    project: ProjectRecord,
    design_provider: DesignProvider,
    visual_provider: VisualInventoryProducer,
    decomposer: WorkPlanProducer,
    owner: str,
    engine_adapters: Mapping[EngineId, EngineAdapter] | None = None,
    allow_list: frozenset[EngineId] | None = None,
    azure_client: AzureClientPort | None = None,
    sabbath: SabbathGateInterface | None = None,
) -> WorkerLoop:
    """The full-phase dispatcher: every job kind vibey enqueues, routed.

    `engine_adapters` overrides resources.engine_adapters -- the faked
    harness injects ScriptedEngines here instead of patching. Engine-driven
    BUILD jobs select their engine per job via the rotation stack
    (SelectingEngineProvider -> EngineSelector SWRR), honoring the
    `allow_list`; selection requires populated engine_health records
    (`vibey doctor --conformance --record` + the worker's startup preflight
    sweep). `azure_client` defaults to the in-memory adapter -- real `az`
    wiring is an explicit later decision, never an accidental default.
    """
    adapters = dict(engine_adapters if engine_adapters is not None else resources.engine_adapters)
    # The one resolver for "which local engines are on" (ADR-0038): the `worker`
    # command asks the same one, so the pool it preflights is the pool this runs.
    # An injected adapter wins (the faked harness passes ScriptedEngines here).
    local = LocalEngineSettings(environ=os.environ, config=project.config)
    for engine_id, local_adapter in local.adapters(LocalEndpointEnvironment(os.environ)).items():
        adapters.setdefault(engine_id, local_adapter)
    # What each engine session may see of this worker's environment: an allow-list,
    # widened only by the project's `engine_environment` object and never onto vibey's
    # own DSN. Built here, from the project record, so a malformed or forbidden
    # declaration stops the worker before any session starts (12.h).
    engine_environment = EngineEnvironmentPolicy.from_config(project.config)
    adapters = {
        engine_id: engine_environment.applied_to(adapter) for engine_id, adapter in adapters.items()
    }
    # `container` isolation runs each loop session in a container behind the egress gate
    # (SECURITY.md 1, ADR-0008); `worktree`, the default, changes nothing. Read from the same
    # record, so a project that asks for isolation it cannot get stops the worker here.
    container_isolation = ContainerIsolation.from_config(project.config)
    adapters = {
        engine_id: container_isolation.applied_to(adapter)
        for engine_id, adapter in adapters.items()
    }
    azure = azure_client if azure_client is not None else InMemoryAzureClientAdapter()
    clock = resources.clock
    notifications = getattr(resources, "notifications", None)
    telemetry_enabled = _telemetry_enabled(project.config)
    tracer = getattr(resources, "telemetry_tracer", None) if telemetry_enabled else None
    metrics = getattr(resources, "telemetry_metrics", None) if telemetry_enabled else None
    repo_root = Path(project.repo_path)
    deploy_state = FileDeploymentStateRepository(repo_root)
    deploy_design_ledger = PostgresReviewLedger(resources.ledger, phase=Phase.DEPLOY_DESIGN)
    deploy_execute_ledger = PostgresReviewLedger(resources.ledger, phase=Phase.DEPLOY_EXECUTE)
    # Composed once: the gate notices a handback gate is announced through are the worker's
    # own, so the failover and the loop share one service and one record of what was sent.
    gate_notices, defects = WORKER_GATE_SEAMS.compose(resources, StructlogAppLogger(owner=owner))
    # Engine failover (ADR-0070). The pool is what the provider will compute from the same two
    # inputs: failover is decided against the engines this worker can actually run.
    failover = ENGINE_FAILOVER_SEAMS.compose(
        store=getattr(resources, "failover_store", None),
        ledger=resources.ledger,
        gates=resources.gates,
        clock=clock,
        repo_root=repo_root,
        operator_config=UserConfigFolder().vibey_toml(),
        probe_directory=UserStateFolder().path() / "failover-probe",
        pool=frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list,
        logger=StructlogAppLogger(owner=owner),
        gate_notices=gate_notices,
        notification_config=project.config,
    )
    engine_provider = SelectingEngineProvider(
        selector=resources.engine_selector,
        health=resources.engine_health_service,
        adapters=adapters,
        jobs=resources.jobs,
        clock=clock,
        owner=owner,
        allow_list=allow_list,
        local_engines=local.enabled_engines,
        metrics=metrics,
        dispatch=_engine_dispatch(resources, project, local.enabled_engines, adapters, allow_list),
        failover=failover.guard,
        failover_prober=failover.prober,
    )
    # The runaway brake: caps come from the project's own config
    # (max_cycle_dollars / max_cycle_turns, set at `vibey new` and changed by
    # `vibey budget`). Without either, spend stays uncapped -- opting in is
    # explicit, never a silent default that would surprise existing projects.
    # The caps are read at every BUILD session through LedgerBudgetSource's own
    # parser, the one `vibey cost` and `vibey budget` report from -- not once,
    # here -- so a cap changed while this worker runs binds the next session,
    # and a project started uncapped can be capped without a restart.
    budget_source = LedgerBudgetSource(resources.ledger, projects=resources.projects)
    wind_down = WindDownOrchestrator(
        ledger=resources.ledger,
        # The pool, like the provider's own selection: a wind-down must hand off to an
        # engine this worker can actually run, never to a stale health row's engine.
        handoff_service=RotationHandoffService(
            resources.engine_selector, allow_list=engine_provider.pool
        ),
        handoffs=resources.handoffs,
        jobs=resources.jobs,
        clock=clock,
        write_ledger=GuardedLedgerWriter(),
        tracer=tracer,
        metrics=metrics,
    )
    # The engine that takes a retried job over from another one is handed the gated no-loss
    # brief, written the way a wind-down's is (ADR-0070): rotation never drops the session's
    # state silently.
    rotation_seed = RotationSeedService(ledger=resources.ledger, write_ledger=GuardedLedgerWriter())
    skills_context = compiler_from_config(project.config, repo_path=repo_root)
    # The person's pastes and files, given to every BUILD run the same way (SP-LOOPS Phase 3).
    # The `[inputs]` limits are read from the person's own `vibey.toml` at each run that has
    # inputs to give (fix round 1, R-B), never from the project's.
    run_inputs = run_inputs_service(resources, run_inputs_limits)
    # One runner for every gate command -- build.verify's gates and diff,
    # build.integrate's gates, REVIEW's automated checks -- built from the
    # project's `gates` config (per-command timeout, kill grace, Python-env
    # isolation; ADR-0018). Unset keys keep the defaults.
    # At `container` isolation the gate commands run in the same box as the sessions that wrote
    # the code they check (SECURITY.md 1), not as the worker's user.
    gate_runner = container_isolation.applied_to_gates(
        SubprocessGateRunner.from_config(project.config)
    )
    run_deadline = _engine_run_deadline(project.config)
    # The person's locked capability snapshot, given to each BUILD run whose loop takes one
    # (SP-LOOPS Phase 4): `[loops]` and the lock are read at each run, never at the worker's start.
    loop_capabilities = loop_capabilities_service(run_deadline)
    # Each BUILD run's own web-only grant from the hub running on this computer, if one is
    # (SP-LOOPS Phase 6, Task 5): looked for at each run, never at the worker's start.
    web_grants = run_web_grants(run_deadline)

    def _recording(
        handler: JobHandler, adapter: EngineAdapter, meter: SpendMeteringLedger
    ) -> JobHandler:
        return RotationRecordingHandler(
            inner=handler,
            health=resources.engine_health_service,
            project_id=project.project_id,
            engine_id=adapter.descriptor.engine_id,
            meter=meter,
            failover=failover.coordinator,
        )

    # One spend meter per job, around the ledger its handler writes through:
    # what the selected engine's session cost is charged to that engine's
    # health record when the job settles (issue #209). The ledger itself sees
    # every event unchanged.
    dependency_wait = DependencyWait(jobs=resources.jobs, clock=clock)

    async def _implement(job: JobRecord) -> JobHandler:
        # Before an engine is chosen: an item that only waits for what it builds on is not an
        # engine selection, and counting each poll as one skewed the rotation's bookkeeping.
        if (deferral := await dependency_wait.deferral(job)) is not None:
            return DeferringHandler(deferral)
        adapter = await engine_provider.select_for(job)
        meter = SpendMeteringLedger(resources.build_ledger, metrics=metrics)
        handler = BuildImplementHandler(
            worktrees=GitWorktreeManager(
                repo_root, naming=WorktreeNaming(job.project_id, job.cycle)
            ),
            provisioner=AgentSurfaceProvisioner(),
            engine=adapter,
            ledger=meter,
            jobs=resources.jobs,
            clock=clock,
            wind_down=wind_down,
            human_gates=resources.gates,
            budget_source=budget_source,
            skills_context=skills_context,
            run_deadline=run_deadline,
            tracer=tracer,
            ultra_ledger=resources.ledger,
            checkpoint=GitCheckpoint(),
            specs=resources.design_specs,
            inputs=run_inputs,
            capabilities=loop_capabilities,
            web=web_grants,
            rotation_seed=rotation_seed,
            isolation=container_isolation.level,
        )
        return _recording(handler, adapter, meter)

    async def _verify(job: JobRecord) -> JobHandler:
        adapter = await engine_provider.select_for(job)
        meter = SpendMeteringLedger(resources.build_ledger, metrics=metrics)
        handler = BuildVerifyHandler(
            worktrees=GitWorktreeManager(
                repo_root, naming=WorktreeNaming(job.project_id, job.cycle)
            ),
            gates=gate_runner,
            reviewer=adapter,
            ledger=meter,
            jobs=resources.jobs,
            clock=clock,
            repair=VerifyRepairPolicy(
                ledger_reader=resources.ledger, clock=clock, gates=resources.gates
            ),
            independence=_independence_policy(project.config, engine_provider.pool, clock),
            run_deadline=run_deadline,
            tracer=tracer,
            isolation=container_isolation.level,
        )
        return _recording(handler, adapter, meter)

    async def _integrate(job: JobRecord) -> JobHandler:
        return BuildIntegrateHandler(
            integration=IntegrationBranch(
                repo_root, naming=WorktreeNaming(job.project_id, job.cycle)
            ),
            gates=gate_runner,
            ledger=resources.build_ledger,
            jobs=resources.jobs,
            clock=clock,
            projects=resources.projects,
            lock=resources.integration_lock,
            ledger_reader=resources.ledger,
            human_gates=resources.gates,
            worktrees=GitWorktreeManager(
                repo_root, naming=WorktreeNaming(job.project_id, job.cycle)
            ),
        )

    media_fanout, media_handlers = _media_seams(resources)
    handlers: dict[str, JobHandler] = {
        "design.interview": DesignInterviewHandler(
            ledger=resources.design_ledger,
            jobs=resources.jobs,
            gates=resources.gates,
            questions=design_provider,
            clock=clock,
            interviewer=design_provider.engine_id,
            projects=resources.projects,
        ),
        "design.research": DesignResearchHandler(
            ledger=resources.design_ledger,
            researcher=design_provider,
            clock=clock,
            engine_id=design_provider.engine_id,
            on_unavailable=_design_research(resources).on_unavailable,
        ),
        "design.synthesize": DesignSynthesizeHandler(
            ledger=resources.design_ledger,
            synthesizer=design_provider,
            specs=resources.design_specs,
        ),
        "design.spec": DesignSpecHandler(specs=resources.design_specs),
        "visual.inventory": VisualInventoryHandler(
            ledger=resources.design_ledger,
            producer=visual_provider,
            inventories=resources.visual_inventories,
            jobs=resources.jobs,
        ),
        "visual.plan": VisualPlanHandler(
            inventories=resources.visual_inventories, media=media_fanout
        ),
        **media_handlers,
        "build.decompose": BuildDecomposeHandler(
            specs=resources.design_specs,
            decomposer=decomposer,
            jobs=resources.jobs,
            checkouts=ProjectCheckoutLocator(resources.projects),
            # `[build.slicing] max_children`, from the project's stored config (ADR-0092).
            slicer=AutoSlicer(
                max_children=BuildConfig.from_data(project.config).slicing.max_children
            ),
        ),
        "review.demo": ReviewDemoHandler(
            specs=resources.design_specs,
            ledger=resources.review_ledger,
            artifacts=FileReviewArtifactWriter(resources.projects),
            jobs=resources.jobs,
            clock=clock,
            # REVIEW's automated checks are the project's own, not vibey's
            # guess: `review.security_commands` / `review.code_review_commands`
            # in the stored config JSON, read the same way the spend caps above
            # are (ADR-0018). Unset keys keep the defaults.
            automated_reviewer=SubprocessAutomatedReviewRunner.from_config(
                project.config,
                projects=resources.projects,
                gates=gate_runner,
            ),
        ),
        "review.collect": ReviewCollectHandler(
            ledger=resources.review_ledger,
            gates=resources.gates,
            jobs=resources.jobs,
            clock=clock,
        ),
        "review.triage": ReviewTriageHandler(
            ledger=resources.review_ledger,
            specs=resources.design_specs,
            jobs=resources.jobs,
            clock=clock,
            projects=resources.projects,
            spec_store=resources.design_specs,
        ),
        "review.deployment_choice": ReviewDeploymentChoiceHandler(
            ledger=resources.review_ledger,
            gates=resources.gates,
            jobs=resources.jobs,
            projects=resources.projects,
            clock=clock,
        ),
        # The last step of a delivered project, and only for one whose `[publish] mode` is not
        # `off`: the choice handler above enqueues it instead of finishing.
        "review.publish": ReviewPublishHandler(
            ledger=resources.review_ledger,
            gates=resources.gates,
            projects=resources.projects,
            specs=resources.design_specs,
            publisher=GitHubPublisher(),
        ),
        "deploy.design": DeployDesignBridgeHandler(
            jobs=resources.jobs,
            projects=resources.projects,
        ),
        "deploy.interview": DeployInterviewHandler(
            ledger=deploy_design_ledger,
            gates=resources.gates,
            clock=clock,
            jobs=resources.jobs,
        ),
        "deploy.synthesize": DeploySynthesizeHandler(
            ledger=deploy_design_ledger,
            clock=clock,
            jobs=resources.jobs,
            spec_store=deploy_state,
        ),
        "deploy.spec": DeployAcceptanceHandler(
            ledger=deploy_design_ledger,
            gates=resources.gates,
            jobs=resources.jobs,
            projects=resources.projects,
            clock=clock,
            spec_provider=deploy_state.load_spec,
            consent_store=deploy_state,
        ),
        "deploy.execute": DeployExecuteHandler(
            ledger=deploy_execute_ledger,
            jobs=resources.jobs,
            projects=resources.projects,
            azure_client=azure,
            clock=clock,
            spec_provider=deploy_state.load_spec,
            consent_provider=deploy_state.load_consent,
        ),
        "deploy.demo": DeployReviewDemoHandler(
            ledger=resources.deploy_review_ledger,
            human_gates=resources.gates,
            jobs=resources.jobs,
            spec_provider=deploy_state.load_spec,
        ),
        "deploy.triage": DeployReviewTriageHandler(
            ledger=resources.deploy_review_ledger,
            human_gates=resources.gates,
            jobs=resources.jobs,
            spec_provider=deploy_state.load_spec,
        ),
        "deploy.route": DeployReviewRoutingHandler(
            ledger=resources.deploy_review_ledger,
            jobs=resources.jobs,
            projects=resources.projects,
            azure_client=azure,
            spec_provider=deploy_state.load_spec,
            consent_provider=deploy_state.load_consent,
        ),
    }
    # A dead letter the queue reaper parked (ADR-0056), settled by its gate's answer.
    handlers[BUS_DEAD_LETTER_KIND] = BusDeadLetterHandler(
        gates=resources.gates, bus=resources.bus, owner=resources.queue_reap.broker_policy()
    )
    # Alias kinds sharing a handler (the handlers themselves guard on both).
    handlers["build.plan"] = handlers["build.decompose"]
    handlers["deploy.accept"] = handlers["deploy.spec"]
    handlers["deploy.graph"] = handlers["deploy.execute"]

    dispatcher = JobDispatcher(
        handlers,
        factories={
            "build.implement": _ClosureFactory(_implement),
            "build.verify": _ClosureFactory(_verify),
            "build.integrate": _ClosureFactory(_integrate),
        },
    )
    return WorkerLoop(
        jobs=resources.jobs,
        gates=resources.gates,
        handler=dispatcher,
        owner=owner,
        lease_for_kind=lease_for_kind,
        logger=StructlogAppLogger(owner=owner),
        notifications=notifications,
        notification_config=project.config,
        tracer=tracer,
        metrics=metrics,
        telemetry_enabled=telemetry_enabled,
        sabbath=sabbath,
        gate_notices=gate_notices,
        defects=defects,
    )


class DatabaseNotConfigured(VibeyError):
    """VIBEY_PG_URL is unset and there is no safe default to invent."""

    def __init__(self) -> None:
        super().__init__(
            "VIBEY_PG_URL is not set. vibey will not guess a database.\n"
            "  export VIBEY_PG_URL=postgresql://user@localhost:5432/vibey"
        )


class UnsupportedPostgresVersion(VibeyError):
    """The configured database is below vibey's PostgreSQL compatibility floor."""

    def __init__(self, value: object) -> None:
        self.value = value
        super().__init__(
            f"PostgreSQL server version {value!r} is not supported; "
            f"vibey requires PostgreSQL {POSTGRES_MIN_MAJOR}+"
        )


def database_url() -> str:
    """The DSN, or an error -- never a guess.

    This used to fall back to postgresql://<user>@localhost:5432/vibey. That
    is not the resolution order the architecture describes (an explicit DSN,
    then a Compose service, then a managed cluster under .vibey/pgdata); it
    was an undocumented shortcut that resolved to whatever database happened
    to be named `vibey` on the machine.

    It cost real data integrity. Eight autonomous BUILD jobs ran the test
    suite in their worktrees with VIBEY_PG_URL unset; every test that called
    build_app() without an explicit url took this fallback and wrote to the
    PRODUCTION database, creating 78 projects in eleven minutes. Nothing
    failed, because a silent default cannot fail -- that is the whole
    problem with it. Refusing is the fix: a tool that writes to a database
    should be told which one.
    """
    url = os.environ.get("VIBEY_PG_URL")
    if not url:
        raise DatabaseNotConfigured
    return url


def migrations_dir() -> Path:
    """The directory the schema's migrations ship in: package data under
    `vibey/infrastructure/db/migrations/`, so a source checkout, the image and an
    installed wheel read the same files. Derived in one place, `MigrationCatalog`,
    because two copies of this answer would drift silently -- and one did: while it was
    `parents[2] / "migrations"` from this file, the wheel shipped no migrations at all.

    A module-level function because every caller that wants the path alone -- the
    cluster preflight and the test suite's database restore -- already imports it."""
    return MigrationCatalog.packaged().directory


@asynccontextmanager
async def build_app(
    *, url: str | None = None, config: VibeyConfig | None = None
) -> AsyncIterator[AppResources]:
    # Read before the pool opens, so a bad VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS
    # fails the start before anything touches the database.
    migrator: MigratorInterface = PostgresMigrator.from_environ(os.environ)
    # The application role's DSN only: build_app never reads the owner's (ADR-0055).
    endpoints = DatabaseEndpoints(app_url=url or database_url())
    pool = await asyncpg.create_pool(endpoints.app_url, min_size=1, max_size=10)
    if pool is None:
        raise RuntimeError("asyncpg did not create a pool")
    bus_recomputer_task: asyncio.Task[None] | None = None
    telemetry_exporter: TelemetryExporterInterface | None = None
    try:
        async with pool.acquire() as conn:
            server_version_num = await conn.fetchval("SHOW server_version_num")
            server_version = parse_postgres_server_version(server_version_num)
            if server_version is None or not server_version.supported:
                raise UnsupportedPostgresVersion(server_version_num)
            # Migrate when this role may (a single-DSN install), else verify; then ask, as the application, whether it could rewrite the
            # ledger (ADR-0055). A single-DSN install still starts -- an upgrade never
            # strands one -- but the worker says so at every start (not every CLI
            # command, whose stdout may be JSON), and `vibey doctor` fails on it.
            preparer: SchemaPreparerInterface = SchemaPreparer(
                migrator=migrator, inspector=LedgerGuardInspector()
            )
            guard = await preparer.prepare(
                conn, endpoints, MigrationCatalog.packaged().migrations()
            )

        resolved_config = config
        vibey_toml = Path("vibey.toml")
        skipped_toml = False
        if resolved_config is None:
            from vibey.infrastructure.engine.config_loader import StartupConfigResolver

            # `./vibey.toml` when there is one, else the environment alone (a cluster pod has no
            # file). A file that cannot be used is logged by the resolver; its [queue] table is
            # still read on its own below, so a skipped file cannot start the reaper on defaults
            # (#1108 review).
            resolver = StartupConfigResolver()
            resolved_config = resolver.resolve(Path.cwd())
            skipped_toml = resolver.skipped_file

        # Built once the config is resolved, because the buffer caps are declared keys
        # (`[telemetry] max_spans` / `max_samples`); nothing above this point uses either.
        telemetry_config = (
            resolved_config.telemetry if resolved_config is not None else TelemetryConfig()
        )
        telemetry_exporter = _build_telemetry_exporter(telemetry_config)
        telemetry_tracer = TelemetryTracer(
            max_spans=telemetry_config.max_spans, exporter=telemetry_exporter
        )
        telemetry_metrics = TelemetryMetrics(
            max_samples=telemetry_config.max_samples, exporter=telemetry_exporter
        )

        adapter_timeout = (
            resolved_config.surfaces.adapter_timeout_seconds
            if resolved_config is not None
            else DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS
        )
        if (
            resolved_config
            and resolved_config.tracker.url
            and resolved_config.tracker.token
            and resolved_config.tracker.workspace_slug
            and resolved_config.tracker.project_id
        ):
            tracker_port: IssueTrackerPort = PlaneTrackerAdapter(
                timeout=adapter_timeout,
                url=resolved_config.tracker.url,
                token=resolved_config.tracker.token,
                workspace_slug=resolved_config.tracker.workspace_slug,
                project_id=resolved_config.tracker.project_id,
            )
        else:
            tracker_port = InMemoryTracker()

        if (
            resolved_config
            and resolved_config.docs.url
            and resolved_config.docs.token_id
            and resolved_config.docs.token_secret
        ):
            docs_port: DocsPort = BookStackDocsAdapter(
                timeout=adapter_timeout,
                url=resolved_config.docs.url,
                token_id=resolved_config.docs.token_id,
                token_secret=resolved_config.docs.token_secret,
                book_id=resolved_config.docs.book_id or 1,
            )
        else:
            docs_port = InMemoryDocs()

        if resolved_config and resolved_config.secrets.url and resolved_config.secrets.token:
            secrets_port: SecretsPort = OpenBaoSecretsAdapter(
                timeout=adapter_timeout,
                url=resolved_config.secrets.url,
                token=resolved_config.secrets.token,
            )
        else:
            secrets_port = InMemorySecrets()

        if (
            resolved_config
            and resolved_config.files.url
            and resolved_config.files.user
            and resolved_config.files.password
        ):
            files_port: FilesPort = NextcloudFilesAdapter(
                timeout=adapter_timeout,
                url=resolved_config.files.url,
                user=resolved_config.files.user,
                password=resolved_config.files.password,
            )
        else:
            files_port = InMemoryFiles()

        if resolved_config and resolved_config.email.smtp_host and resolved_config.email.smtp_port:
            email_port: EmailPort = ForwardEmailAdapter(
                timeout=adapter_timeout,
                smtp_host=resolved_config.email.smtp_host,
                smtp_port=resolved_config.email.smtp_port,
                username=resolved_config.email.username,
                password=resolved_config.email.password,
                from_email=resolved_config.email.from_email,
            )
        else:
            email_port = InMemoryEmail()

        if (
            resolved_config
            and resolved_config.sms.url
            and resolved_config.sms.username
            and resolved_config.sms.password
        ):
            sms_port: SmsPort = KannelSmsAdapter(
                timeout=adapter_timeout,
                url=resolved_config.sms.url,
                username=resolved_config.sms.username,
                password=resolved_config.sms.password,
                sender=resolved_config.sms.sender or "vibey",
            )
        else:
            sms_port = InMemorySms()

        if resolved_config and resolved_config.messaging.url and resolved_config.messaging.token:
            messaging_port: MessagingPort = MatrixMessagingAdapter(
                timeout=adapter_timeout,
                url=resolved_config.messaging.url,
                token=resolved_config.messaging.token,
            )
        else:
            messaging_port = InMemoryMessaging()

        if (
            resolved_config
            and resolved_config.config_store.url
            and resolved_config.config_store.token
            and resolved_config.config_store.project_id
        ):
            from vibey.infrastructure.engine.config_store.infisical import (
                InfisicalConfigStoreAdapter,
            )

            config_store_port: ConfigStorePort = InfisicalConfigStoreAdapter(
                timeout=adapter_timeout,
                url=resolved_config.config_store.url,
                token=resolved_config.config_store.token,
                project_id=resolved_config.config_store.project_id,
                environment=resolved_config.config_store.environment,
            )
        else:
            from vibey.infrastructure.engine.config_store.in_memory import InMemoryConfigStore

            config_store_port = InMemoryConfigStore()

        if resolved_config and resolved_config.cache.url:
            from vibey.infrastructure.engine.cache.redis import RedisCacheAdapter

            cache_port: CachePort = RedisCacheAdapter(
                url=resolved_config.cache.url, timeout=adapter_timeout
            )
        else:
            from vibey.infrastructure.engine.cache.in_memory import InMemoryCache

            cache_port = InMemoryCache()

        # With no vibey.toml -- a cluster pod, whose working directory is the worktrees
        # volume -- the bus and the reaper's thresholds come from the environment alone,
        # which is where the chart renders them (ADR-0056). A malformed value raises.
        declared = resolved_config if resolved_config is not None else ENVIRONMENT_CONFIG.load()
        bus_settings = declared.bus
        reap_settings: QueueReapConfigInterface = declared.queue.reap
        defect_settings: QueueDefectConfigInterface = declared.queue.defect
        # A skipped vibey.toml leaves this at what the environment alone declares, and so at
        # the default -- a person waits for the reading -- unless the operator said otherwise.
        design_research_settings: DesignResearchConfigInterface = declared.design.research
        if skipped_toml:
            # A vibey.toml the surfaces could not use is still the operator's word on the
            # reaper: its [queue] table is read on its own, and a malformed one fails the
            # start rather than falling back to an enabled reaper on defaults.
            queue_settings = QUEUE_CONFIG.load(vibey_toml, environ=os.environ)
            reap_settings = queue_settings.reap
            defect_settings = queue_settings.defect
        bus_inspector: BusInspectorPort | None = None
        bus_port: BusPort
        if bus_settings.url and bus_settings.username and bus_settings.password:
            from vibey.infrastructure.engine.bus.dispatch import (
                BusDispatchAdapter,
                BusDispatchSelection,
                WeeklyBusDispatchRecomputer,
            )
            from vibey.infrastructure.engine.bus.rabbitmq import RabbitMqBusAdapter
            from vibey.infrastructure.engine.bus.rabbitmq_inspector import RabbitMqBusInspector

            base_bus: BusPort = RabbitMqBusAdapter(
                timeout=adapter_timeout,
                url=bus_settings.url,
                username=bus_settings.username,
                password=bus_settings.password,
                vhost=bus_settings.vhost,
            )
            mode = bus_settings.mode
            if mode == "auto":
                cached = BusDispatchSelection.from_cache(
                    user_cache_path("vibey") / "bus-dispatch-benchmark.json"
                )
                mode = cached or "singleton"
            bus_port = (
                base_bus
                if mode == "singleton"
                else BusDispatchAdapter(
                    base_bus, mode, hybrid_concurrency=bus_settings.hybrid_concurrency
                )
            )
            recomputer = WeeklyBusDispatchRecomputer(
                base_bus,
                user_cache_path("vibey") / "bus-dispatch-benchmark.json",
                hybrid_concurrency=bus_settings.hybrid_concurrency,
            )

            async def recompute_weekly() -> None:
                while True:
                    with suppress(Exception):
                        await recomputer.run_once_if_due()
                    await asyncio.sleep(WeeklyBusDispatchRecomputer.WEEK_SECONDS)

            bus_recomputer_task = asyncio.create_task(recompute_weekly())
            bus_inspector = RabbitMqBusInspector(
                url=bus_settings.url,
                username=bus_settings.username,
                password=bus_settings.password,
                vhost=bus_settings.vhost,
            )
        else:
            from vibey.infrastructure.engine.bus.in_memory import InMemoryBus

            bus_port = InMemoryBus()

        if (
            resolved_config
            and resolved_config.blob.url
            and resolved_config.blob.access_key
            and resolved_config.blob.secret_key
        ):
            from vibey.infrastructure.engine.blob.garage import GarageBlobAdapter

            blob_port: BlobPort = GarageBlobAdapter(
                timeout=adapter_timeout,
                url=resolved_config.blob.url,
                access_key=resolved_config.blob.access_key,
                secret_key=resolved_config.blob.secret_key,
                region=resolved_config.blob.region,
            )
        else:
            from vibey.infrastructure.engine.blob.in_memory import InMemoryBlob

            blob_port = InMemoryBlob()

        if resolved_config and resolved_config.siem.url:
            from vibey.infrastructure.engine.siem.wazuh import WazuhSiemAdapter

            siem_port: SiemPort = WazuhSiemAdapter(
                timeout=adapter_timeout,
                url=resolved_config.siem.url,
                username=resolved_config.siem.username,
                password=resolved_config.siem.password,
            )
        else:
            from vibey.infrastructure.engine.siem.in_memory import InMemorySiem

            siem_port = InMemorySiem()

        notifications = NotificationService(
            messaging=messaging_port,
            messaging_room=resolved_config.messaging.room_id if resolved_config else None,
            email=email_port,
            sms=sms_port,
        )
        projects = PostgresProjectRepository(
            pool,
            notifications=notifications,
        )
        ledger = PostgresLedgerRepository(pool, telemetry=telemetry_metrics)

        # Build rotation infrastructure (Phase E1)
        engine_health_repo = PostgresEngineHealthRepository(pool)
        rotation_cursors = PostgresRotationCursorRepository(pool)
        engine_health_service = EngineHealthService(engine_health_repo)
        conductor_preflight = ConductorPreflight(
            health=engine_health_service,
            feasibility=VibeyGhFeasibilityAdapter(),
        )
        engine_selector = EngineSelector(
            health_service=engine_health_service,
            cursor_repository=rotation_cursors,
            descriptors=BY_ENGINE_ID,
        )
        rotation_handoff = RotationHandoffService(engine_selector)

        # Build engine adapters
        engine_adapters = {
            desc.engine_id: LoopProcessAdapter(descriptor=desc) for desc in DEFAULT_DESCRIPTORS
        }

        jobs = PostgresJobRepository(
            pool, reap_thresholds=reap_settings.thresholds(), telemetry=telemetry_metrics
        )
        clock = SystemClock()
        queue_reaper = QueueReaper(
            store=PostgresQueueReapStore(pool, thresholds=reap_settings.thresholds()),
            bus=bus_inspector,
            config=reap_settings,
            clock=clock,
            logger=StructlogAppLogger(owner="queue-reaper"),
        )
        gates = PostgresHumanGateRepository(pool, telemetry=telemetry_metrics)
        gate_notice_store = PostgresGateNoticeStore(pool)
        notice_settings = (
            resolved_config.notifications if resolved_config is not None else NotificationsConfig()
        )
        gate_reminder = GateReminder(
            gates=gates,
            projects=projects,
            store=gate_notice_store,
            notices=GateNoticeService(
                sink=notifications,
                store=gate_notice_store,
                logger=StructlogAppLogger(owner="gate-reminder"),
            ),
            clock=clock,
            logger=StructlogAppLogger(owner="gate-reminder"),
            interval_seconds=notice_settings.sweep_interval_seconds,
        )
        yield AppResources(
            projects=projects,
            jobs=jobs,
            gates=gates,
            ledger=ledger,
            design_ledger=PostgresDesignLedger(ledger),
            design_specs=FileDesignSpecRepository(projects),
            visual_inventories=FileVisualInventoryRepository(projects),
            build_ledger=PostgresBuildLedger(ledger),
            review_ledger=PostgresReviewLedger(ledger),
            deploy_review_ledger=PostgresReviewLedger(ledger, phase=Phase.DEPLOY_REVIEW),
            engine_health_repo=engine_health_repo,
            rotation_cursors=rotation_cursors,
            engine_health_service=engine_health_service,
            conductor_preflight=conductor_preflight,
            engine_selector=engine_selector,
            rotation_handoff=rotation_handoff,
            engine_adapters=engine_adapters,
            handoffs=PostgresHandoffRepository(pool),
            clock=clock,
            notifications=notifications,
            telemetry_tracer=telemetry_tracer,
            telemetry_metrics=telemetry_metrics,
            tracker=tracker_port,
            docs=docs_port,
            secrets=secrets_port,
            files=files_port,
            email=email_port,
            sms=sms_port,
            messaging=messaging_port,
            config_store=config_store_port,
            cache=cache_port,
            bus=bus_port,
            blob=blob_port,
            siem=siem_port,
            queue_priority=QueuePriorityService(
                projects=projects,
                jobs=jobs,
                store=PostgresJobPriorityStore(pool),
                grants=ProjectPriorityGrantReader(),
                caller=ProcessCaller(),
                clock=clock,
            ),
            project_budgets=ProjectBudgetService(
                projects=projects,
                ledger=ledger,
                store=PostgresProjectBudgetStore(pool),
                gates=gates,
                caller=ProcessCaller(),
                clock=clock,
            ),
            project_abandonment=ProjectAbandonment(
                store=PostgresProjectAbandonmentStore(pool, projects=projects),
                caller=ProcessCaller(),
            ),
            ultra=UltraControlService(
                projects=projects,
                ledger=ledger,
                store=PostgresUltraControlStore(pool),
                caller=ProcessCaller(),
                clock=clock,
                device=platform.node() or "unknown host",
            ),
            gate_answers=GateAnswerService(gates=gates, caller=ProcessCaller()),
            wakeup=JobWakeupOpener(endpoints.app_url),
            integration_lock=PostgresAdvisoryLock(pool),
            ledger_guard=guard,
            queue_reaper=queue_reaper,
            queue_reap=reap_settings,
            gate_notice_store=gate_notice_store,
            job_failures=PostgresJobFailureHistory(pool),
            gate_reminder=gate_reminder,
            gate_timeouts=GateTimeoutSweep(
                gates=gates,
                projects=projects,
                answers=GateAnswerService(gates=gates, caller=ProcessCaller()),
                clock=clock,
                logger=StructlogAppLogger(owner="gate-timeout"),
                interval_seconds=notice_settings.sweep_interval_seconds,
            ),
            queue_defect=defect_settings,
            design_research=design_research_settings,
            engine_dispatch_store=PostgresEngineDispatchStore(pool),
            failover_store=PostgresFailoverStore(pool),
            telemetry_exporter=telemetry_exporter,
        )
    finally:
        if telemetry_exporter is not None:
            # Flush what the batching processor and periodic reader still hold: the last
            # job's spans are exactly the ones an operator is looking for.
            telemetry_exporter.shutdown()
        if bus_recomputer_task is not None:
            bus_recomputer_task.cancel()
            with suppress(asyncio.CancelledError):
                await bus_recomputer_task
        await pool.close()


@dataclass(frozen=True, slots=True)
class AcpMachine:
    """What `vibey acp`'s bootstrap may change on this computer, once its grant allows it: the
    clients' MCP registrations, a PostgreSQL install, the user-level hub and worker units and the
    service manager that loads them (ADR-0101), and the one lock per user that keeps a second
    editor window from doing any of it at the same time. A value type (ADR-0016 exempts it)."""

    connector: HostConnectorInterface
    postgres: PostgresInstallerInterface
    lock: BootstrapLockInterface
    units: ServiceUnitsInterface | None = None
    loader: ServiceLoaderInterface | None = None
    searxng: SearxngProvisionerInterface | None = None
    """The local SearXNG vibey installs and runs (ADR-0102), in the user's configuration folder."""


def acp_user_config() -> Path:
    """The user's own `vibey.toml`: in their configuration folder (`~/Library/Application
    Support/vibey` on macOS, `$XDG_CONFIG_HOME/vibey` elsewhere), the folder that already holds
    `supervisor.env`. What `vibey acp` may do outside the folder an editor opened -- load units,
    write client configs, install PostgreSQL -- is granted here, never by a project's file
    (ADR-0101)."""
    # A relative XDG_CONFIG_HOME would put "the user's" file inside whatever folder vibey runs
    # in -- a project's; `UserConfigFolder` refuses it, as `SupervisorHost` does for its paths.
    return UserConfigFolder(user_config_path).vibey_toml()


def running_vibey() -> str | None:
    """The running install's own `vibey` launcher, absolute: the console script beside this
    interpreter. None when there is none. A unit or a client config vibey writes on its own
    runs this, never a configured path or a PATH lookup (ADR-0101)."""
    launcher = Path(sys.executable).parent / "vibey"
    return str(launcher) if launcher.is_file() and os.access(launcher, os.X_OK) else None


def loops_bundle_settings() -> LoopsBundleSettings:
    """`[loops]`, read with the ADR-0101 trust rule over the on-disk table reader (SP-LOOPS).
    The person's path for `load` is `acp_user_config()`."""
    return LoopsBundleSettings(TomlTrustedTableReader())


def run_inputs_settings_loader() -> RunInputsSettingsLoader:
    """`[inputs]`, read from the person's own file only over the on-disk table reader (SP-LOOPS
    Phase 3). The person's path for `load` is `acp_user_config()`."""
    return RunInputsSettingsLoader(TomlTrustedTableReader())


def run_inputs_limits() -> RunInputsSettings:
    """`[inputs]` from the person's own `vibey.toml`, read when a BUILD run is given its inputs
    (so a change binds the next run, and a worker with no inputs to give reads nothing); a
    project's file is never heard on limits (fix round 1: R-B, R-H)."""
    return run_inputs_settings_loader().load(acp_user_config(), None).settings


def run_inputs_root() -> Path:
    """Where every project's run inputs are stored by default: `inputs/` in the person's own
    state folder, one folder per project id, never inside a checkout (SP-LOOPS Phase 3, fix
    round 1: R-A). `[inputs] store_dir` names another folder (ADR-0105)."""
    return UserStateFolder(user_state_path).inputs()


def run_inputs_location() -> InputStoreLocation:
    """`[inputs] store` and its keys, from the person's own `vibey.toml` only (ADR-0105)."""
    return run_inputs_settings_loader().load(acp_user_config(), None).settings.store


def run_inputs_http_client(location: InputStoreLocation) -> httpx.Client:
    """The HTTP client a SeaweedFS input store speaks through: `[inputs] timeout_seconds`, no
    redirect followed and no proxy taken from the environment, so every request goes to the
    endpoint the person named (ADR-0105)."""
    return httpx.Client(
        timeout=location.timeout_seconds,
        follow_redirects=False,
        # No proxy from the environment: signed requests go to the endpoint, and nowhere else
        # (review N5).
        trust_env=False,
    )


def seaweedfs_input_store(
    location: InputStoreLocation,
    clock: Clock | None = None,
    *,
    client: httpx.Client | None = None,
    environ: Mapping[str, str] | None = None,
) -> SeaweedFsInputStore:
    """The SeaweedFS input store `location` names, signed by the family's one signer with the
    credentials read from the two environment variables `[inputs]` names (in `environ`, else
    this process's environment). A variable that is unset or empty is a `ConfigError` naming
    the variable, never a value. Composition only."""
    env = environ if environ is not None else os.environ
    unset = [
        name for name in (location.access_key_env, location.secret_key_env) if not env.get(name)
    ]
    if unset:
        raise ConfigError(
            str(acp_user_config()),
            f'[inputs] store = "seaweedfs" reads its credentials from {", ".join(unset)}, which '
            "is not set in this environment",
        )
    signer = S3RequestSigner(
        env[location.access_key_env], env[location.secret_key_env], location.region
    )
    return SeaweedFsInputStore(
        location,
        clock if clock is not None else SystemClock(),
        signer=signer,
        client=client if client is not None else run_inputs_http_client(location),
    )


def run_inputs_store(
    resources: AppResources, location: InputStoreLocation | None = None
) -> InputStoreInterface:
    """The run input store `[inputs]` names (`location`, else `run_inputs_location()`): the
    hash-addressed store at `store_dir` or `run_inputs_root()`, or `seaweedfs_input_store`. The
    CLI and the worker both build their store here, so they cannot disagree about where inputs
    live (N7). Composition only."""
    where = location if location is not None else run_inputs_location()
    if where.kind == "local":
        root = Path(where.store_dir) if where.store_dir is not None else run_inputs_root()
        return HashAddressedInputStore(root, resources.clock, files=NoFollowFiles())
    return seaweedfs_input_store(where, resources.clock)


def run_inputs_service(
    resources: AppResources,
    limits: Callable[[], RunInputsSettings],
    location: InputStoreLocation | None = None,
) -> RunInputsService:
    """A project's run inputs (SP-LOOPS Phase 3): the store `run_inputs_store` composes, the
    one no-follow file adapter for the run folders, the project records, and the ledger adapter
    that records each add's digest, kind and size and says which inputs were added. Composition
    only."""
    return RunInputsService(
        # Composed on first use (review I4): a worker reads `[inputs]` and the store's
        # credentials only when a BUILD run has inputs to give, so a broken table or unset
        # variables fail that run, never the worker's start.
        store=LazyInputStore(lambda: run_inputs_store(resources, location)),
        projects=resources.projects,
        ledger=PostgresRunInputLedger(resources.ledger),
        clock=resources.clock,
        limits=limits,
        writer=NoFollowFiles(),
    )


@asynccontextmanager
async def run_inputs_app(settings: RunInputsSettings) -> AsyncIterator[RunInputsInterface]:
    """`run_inputs_service` over a freshly opened app: what `vibey inputs` runs. Its store is the
    one `settings` names, the same file the limits came from."""
    async with build_app() as resources:
        yield run_inputs_service(resources, lambda: settings, settings.store)


LOOPS_STORE: Final = "loops"
"""The loop capability store's folder, beside the person's own `vibey.toml` (SP-LOOPS Task 7)."""
ENGINE_DISTRIBUTION: Final = "vibey-engine"


def loops_table_reader() -> TomlTrustedTableReader:
    """The on-disk reader of one `vibey.toml` table, as `[loops]` commands read the person's own
    raw table before they change it (SP-LOOPS Task 7)."""
    return TomlTrustedTableReader()


def loops_table_writer() -> TomlTrustedTableWriter:
    """The one writer of a `vibey.toml` table (comments outside it kept, 0600, atomic)."""
    return TomlTrustedTableWriter()


def loops_shipped_source() -> str:
    """What the marketplace in the installed wheel is locked as: the installed release,
    `vibey-engine <version>` from the package metadata (this module's version when vibey runs
    from a tree with no metadata). An upgrade is a new source, so the shipped marketplace locks
    itself again; the same release with other content is a mismatch (SP-LOOPS Task 6)."""
    try:
        version = importlib.metadata.version(ENGINE_DISTRIBUTION)
    except importlib.metadata.PackageNotFoundError:
        version = __version__
    return f"{ENGINE_DISTRIBUTION} {version}"


def loops_shipped_root() -> Path:
    """The folder the shipped marketplace is read and locked from.

    Installed, it is the wheel's `vibey_skills/marketplace/`, whose manifest is the packaged
    rendering of the repository's root manifest (every plugin, SP-LOOPS Phase 3c). From a
    source checkout `vibey.bootstrap.skills.package_facade.marketplace_root()` falls back to the skills tenant, whose
    own manifest lists only that tenant's plugins; the repository root's manifest lists every
    member's, so a checkout locks that one instead. The resolver's shipped lock covers only the
    manifest and the folders it lists (`CapabilityResolver._shipped_scope`), so the rest of the
    checkout is not read."""
    repository = Path(__file__).resolve().parents[4]
    tenant = repository / "src" / "vibey_tools" / "skills"
    try:
        root: Path | None = marketplace_root()
    except FileNotFoundError:
        # An editable install whose skills tenant carries no manifest of its own (review B1):
        # the repository root's, when it is there, is still the shipped marketplace.
        root = None
    in_checkout = root is None or root.resolve() == tenant.resolve()
    if in_checkout and (repository / LOOPS_MANIFEST).is_file():
        return repository
    if root is None:
        raise FileNotFoundError(
            f"no shipped marketplace: neither the skills tenant nor {repository} carries "
            f"{LOOPS_MANIFEST}"
        )
    return root


def loops_marketplace_store(user_config: Path) -> MarketplaceStoreInterface:
    """The person's marketplace store, `<their configuration folder>/loops`: the lock, the
    fetched marketplaces and the run snapshots. `user_config` is `acp_user_config()`, never a
    project's file. git sources go through `GitMarketplaceFetcher`, absolute folders through
    `LocalMarketplaceCopier`; the shipped marketplace is `loops_shipped_root()`."""
    return MarketplaceStore(
        user_config.parent / LOOPS_STORE,
        fetchers={"git": GitMarketplaceFetcher(), "local": LocalMarketplaceCopier()},
        shipped_root=loops_shipped_root,
    )


def loops_resolver(store: MarketplaceStoreInterface) -> CapabilityResolverInterface:
    """The resolver over `store`'s lock and snapshot folder, the shipped marketplace locked as
    `loops_shipped_source()`."""
    return CapabilityResolver(
        store.lock_path, store.snapshots, shipped_source=loops_shipped_source()
    )


def loops_config_lock() -> SidecarLockInterface:
    """The file lock `vibey loops` holds beside the person's `vibey.toml` while it reads, changes
    and writes `[loops]` (`.vibey.toml.flock`, a bounded wait)."""
    return SidecarLock()


def loops_snapshot_pruner() -> SnapshotPruner:
    """What `vibey loops snapshots prune` removes old run snapshots with, what a BUILD run's
    folder is removed with when it ends, and what a worker sweeps with as it starts."""
    return SnapshotPruner()


def loop_capabilities_service(
    run_deadline: timedelta | None = None, *, user_config: Path | None = None
) -> LoopCapabilitiesService:
    """A BUILD run's capability snapshot (SP-LOOPS Phase 4, Task 8): the person's own `[loops]`
    (`user_config`, else `acp_user_config()`), the store beside it, the resolver over that
    store's lock and snapshot folder, the document store, the pruner, and the `vibey-web`
    connector a run holding a web grant is given, which runs the `vibey` beside this interpreter
    (`VibeyCommand`, SP-LOOPS Phase 6). `run_deadline` is the engine run deadline the sweep must
    outlast (R10); without one, the deadline a project with no `[engines]` gets
    (`VIBEY_ENGINE_MAX_RUN_MINUTES`, else 240 minutes). Building it reads nothing but where the
    `vibey` launcher is; each run reads `[loops]` and the lock afresh, so a change binds the next
    run. Composition only."""
    person = user_config if user_config is not None else acp_user_config()
    store = loops_marketplace_store(person)
    return LoopCapabilitiesService(
        settings=loops_bundle_settings(),
        marketplaces=store,
        resolver=loops_resolver(store),
        documents=SnapshotDocumentStore(),
        pruner=loops_snapshot_pruner(),
        user_config=person,
        run_deadline=run_deadline if run_deadline is not None else _engine_run_deadline({}),
        logger=StructlogAppLogger(owner="loop-capabilities"),
        # A claudeloop run's `vibey-web` connector runs the `vibey` installed beside this one,
        # found the way the local runner finds it (SP-LOOPS Phase 6, Task 6).
        web_connector=WebConnector(VIBEY_COMMAND.resolve()),
    )


def run_web_grants(run_deadline: timedelta, *, state_dir: Path | None = None) -> RunWebGrants:
    """Each BUILD run's web access (SP-LOOPS Phase 6, Task 5): the hub running on this computer,
    found in `state_dir` -- else the person's own `[hub] state_dir`, read from
    `acp_user_config()` as `vibey hub start` writes it there -- the way every client finds it,
    and the run's own web-only principal, minted into that folder's session registry with a token
    file in the run's own folder, expiring at `run_deadline` plus the margin (R4). Building it
    reads `[hub]` once and touches nothing else. Composition only."""
    if state_dir is None:
        state_dir = acp_state_dir(acp_user_config())
    logger = StructlogAppLogger(owner="session-web")
    return RunWebGrants(
        hub=RunningHub(state_dir, logger=logger),
        principals=SessionWebPrincipals(
            tokens=SecretsSessionTokenSource(),
            files=SessionTokenStore(),
            registry=SessionRegistry(state_dir),
            run_deadline=run_deadline,
            logger=logger,
        ),
        logger=logger,
    )


def session_registry_sweep(*, state_dir: Path | None = None) -> SessionRegistrySweep:
    """The sweep of the session principals a crashed or killed worker never revoked (SP-LOOPS
    Phase 6, Task 7; R4): the registry in `state_dir` -- else the person's own `[hub] state_dir`,
    where `run_web_grants` mints them -- judged by the wall clock both mint and hub use. Building
    it reads `[hub]` once and touches nothing else. Composition only."""
    if state_dir is None:
        state_dir = acp_state_dir(acp_user_config())
    return SessionRegistrySweep(SessionRegistry(state_dir))


def acp_state_dir(config_path: Path) -> Path:
    """Where `vibey acp` keeps its connect marker and setup lock: the hub's state directory
    (`[hub] state_dir` in the user's own `vibey.toml`), or its default when `[hub]` cannot be
    read -- the bootstrap still has a place for them, and the doctor says what is wrong."""
    try:
        return HUB_SETTINGS.load(config_path).state_dir
    except ConfigError:
        return HubSettings().state_dir


def acp_machine(
    settings: AcpSettings, *, user_config: Path, launcher: str | None = None
) -> AcpMachine:
    """The real `AcpMachine`, under `acp_state_dir(user_config)`. Building it touches nothing;
    only the bootstrap's steps do. PostgreSQL's read-only checks are bounded by
    `[acp] bootstrap_timeout_seconds`, each install command by `[acp] install_timeout_seconds`.
    The service manager is this platform's (launchd on macOS, `systemd --user` elsewhere), asked
    through `ServiceManagerRunner`, each command bounded by `bootstrap_timeout_seconds`.

    Trust (ADR-0101): `[hub]` and `[supervisor]` come from `user_config` only, never the folder
    the editor opened; the units and the clients' MCP entries run `launcher` (default: the
    running install's, `running_vibey()`) or this interpreter, never a configured command; and
    the units' files must lie in the user's home."""
    state_dir = acp_state_dir(user_config)
    pinned = launcher if launcher is not None else running_vibey()
    runner = ServiceManagerRunner(
        timeout_seconds=settings.bootstrap_timeout_seconds, uid=os.getuid()
    )
    host = SupervisorHost(
        LAUNCHD if sys.platform == "darwin" else SYSTEMD,
        home=Path.home(),
        environ=os.environ,
        uid=os.getuid(),
        run=runner,
    )
    planner = SupervisorPlanner()
    units = AcpServiceUnits(
        host,
        SupervisorInstaller(
            host, planner, TimerUnitRenderer(), which=lambda name: None, python=sys.executable
        ),
        planner,
        SupervisorSettingsLoader(),
        config_path=user_config,
        workdir=settings.service_workdir,
        state_dir=state_dir,
        launcher=pinned,
        start_hub=functools.partial(default_hub_starter, cwd=user_config.parent),
        roots=(Path.home(),),
    )
    return AcpMachine(
        connector=HostConnector(
            state_dir=state_dir,
            version=__version__,
            installer=HostInstaller(which=lambda name: pinned, python_executable=sys.executable),
        ),
        postgres=AcpPostgresInstaller(
            AcpCommandRunner(timeout_seconds=settings.install_timeout_seconds),
            probe_runner=AcpCommandRunner(timeout_seconds=settings.bootstrap_timeout_seconds),
        ),
        lock=BootstrapLock(state_dir),
        units=units,
        loader=ServiceLoader(host, runner, os.getuid(), euid=os.geteuid()),
        searxng=SearxngProvisioner(
            searxng_runtime(settings),
            SearxngFiles.personal(user_config.parent),
            label=lambda: units.label(SEARXNG),
        ),
    )


def searxng_stopped(
    units: ServiceUnitsInterface | None, searxng: SearxngProvisionerInterface | None, label: str
) -> bool:
    """Whether `label` is vibey's SearXNG unit and the person stopped it for good (`vibey acp
    unload`): the keep-alive then lets go of it (ADR-0102)."""
    if units is None or searxng is None:
        return False
    try:
        mine = units.label(SEARXNG)
    except ValueError:
        return False
    return label == mine and searxng.disabled()


def searxng_runtime(settings: AcpSettings) -> ContainerRuntime:
    """podman, else docker from vibey's trusted folders, driven through the ACP process-group
    runner with `CONTAINER_VARIABLES` only (never a `DOCKER_HOST`): a pull bounded by `[acp] install_timeout_seconds`, every other
    command by `bootstrap_timeout_seconds` (ADR-0102)."""
    return ContainerRuntime(
        runner=AcpCommandRunner(
            timeout_seconds=settings.bootstrap_timeout_seconds, kept=CONTAINER_VARIABLES
        ),
        pull_runner=AcpCommandRunner(
            timeout_seconds=settings.install_timeout_seconds, kept=CONTAINER_VARIABLES
        ),
    )


def searxng_serve(
    settings: AcpSettings, *, user_config: Path, unit: str | None = None
) -> SearxngServeInterface:
    """What the SearXNG unit runs: the person's record and settings, the runtime vibey finds,
    and the label `[supervisor] label_prefix` gives it in their own `vibey.toml` (ADR-0102);
    `unit` is the label the unit says it was loaded under. Building it touches nothing."""

    def label() -> str:
        return f"{SupervisorSettingsLoader().load(user_config).label_prefix}.{SEARXNG}"

    return SearxngServe(
        SearxngFiles.personal(user_config.parent),
        searxng_runtime(settings),
        label=label,
        unit=unit,
    )


def build_acp_agent(
    *,
    settings: AcpSettings,
    channel: ClientChannelInterface,
    gateway: HubGatewayInterface | None = None,
    doctor_probes: Sequence[DoctorProbeInterface] = (),
    connector: HostConnectorInterface | None = None,
    postgres: PostgresInstallerInterface | None = None,
    lock: BootstrapLockInterface | None = None,
    units: ServiceUnitsInterface | None = None,
    loader: ServiceLoaderInterface | None = None,
    searxng: SearxngProvisionerInterface | None = None,
    fold_case: Callable[[str], bool] = FOLDER_CASE.folds,
) -> AcpAgentInterface:
    """Compose the ACP agent `vibey acp` serves (SP-ACP).

    The hub is reached through a `HubGateway` like `vibey mcp`'s, as the scoped agent
    principal; the chat parser and tool catalogue are the hub's own. Its starter is bounded
    (`BoundedHubStarter`): a read that finds no hub hears "the hub is away" at once, and at most
    one `vibey hub start` per `[acp] hub_start_seconds` runs, on a thread of its own. Each prompt
    gets a fresh `AcpPromptTurn`, which puts the open gates the hub lists to the client through
    one `AcpGatePrompter` (spend gates are never offered). Session and turn ids are random
    UUIDs, so a request id built from them (`acp-<session>-<turn>`) never repeats across
    processes.

    The turn and the prompter write through `AcpJournalingChannel`, so what a turn shows is kept
    in the session's log on the hub (`AcpSessionJournal`); the live feed, the agent's own
    updates (commands, modes, a replay) and the bootstrap's go to the client directly and are
    not kept that way.

    `AcpBootstrap` runs `doctor_probes`, `connector` and `postgres` under `[acp]`'s grant; each
    one left out is a step that says nothing, and with none of them there is no bootstrap.
    With `units` and `loader` it also loads the user-level services (step 3) and an
    `AcpKeepAlive` keeps them running (ADR-0101); with `searxng` too, `AcpSearxngStep` offers the
    local SearXNG once per process and step 3 keeps one vibey installed running (ADR-0102). The
    gateway's starter is a `HubStartRouter`,
    deciding per call: while the keep-alive owns the hub's unit, a read that finds no hub only
    asks the keep-alive for a probe (it alone restarts the unit, under the lock); otherwise the
    bounded `vibey hub start` runs, in the user's configuration folder. Probing the hub
    (`healthy`) never starts or restarts it. `vibey acp` passes doctor's local sections and
    `acp_machine`'s parts.
    """
    granted = settings.auto_bootstrap and settings.auto_services
    services = units is not None and loader is not None and granted
    # A hub `vibey acp` starts runs in the user's configuration folder and reads their file.
    router = HubStartRouter(
        BoundedHubStarter(
            functools.partial(default_hub_starter, cwd=acp_user_config().parent),
            window_seconds=settings.hub_start_seconds,
        )
    )
    hub = AcpHubClient(
        gateway=gateway
        if gateway is not None
        else HubGateway(
            # `[hub]` -- the state folder, its agent token, the serving record -- is the user's
            # (ADR-0101): the hub the units run reads the same file, and a project's
            # `vibey.toml` never decides where a token is made or which hub is spoken to.
            config_path=acp_user_config,
            starter=router,
        ),
        tools=HOST_TOOL_CATALOG,
    )
    modes = AcpModes(settings)
    mapper = AcpUpdateMapper()
    gate_mapper = GatePermissionMapper.from_settings(settings)
    journal = AcpSessionJournal(hub, settings, channel, mapper)
    kept = AcpJournalingChannel(channel, journal, SESSION_REPLAY)
    gates = AcpGatePrompter(kept, hub, settings, modes, mapper, gate_mapper, HOST_TOOL_CATALOG)
    bootstrap: AcpBootstrapInterface | None = None
    if doctor_probes or connector is not None or postgres is not None or services:
        held = lock if lock is not None else BootstrapLock(acp_state_dir(acp_user_config()))
        keep_alive: AcpKeepAliveInterface | None = None
        if services and loader is not None:
            keep_alive = AcpKeepAlive(
                loader,
                hub,
                held,
                channel,
                mapper,
                settings,
                units=units,
                stopped=functools.partial(searxng_stopped, units, searxng),
            )
            router.attach(keep_alive)
        searxng_step = (
            AcpSearxngStep(
                settings, searxng, units, loader, channel, mapper, modes, keep_alive=keep_alive
            )
            if services and searxng is not None and units is not None and loader is not None
            else None
        )
        bootstrap = AcpBootstrap(
            settings,
            DoctorChecks(doctor_probes) if doctor_probes else None,
            connector,
            postgres,
            channel,
            mapper,
            held,
            modes,
            units=units if services else None,
            loader=loader if services else None,
            hub=hub if services else None,
            keep_alive=keep_alive,
            searxng=searxng_step,
        )

    def new_turn() -> AcpPromptTurnInterface:
        return AcpPromptTurn(kept, hub, settings, modes, mapper, HUB_CHAT, HOST_TOOL_CATALOG, gates)

    return AcpAgent(
        channel,
        hub,
        settings,
        modes,
        mapper,
        HUB_CHAT,
        HOST_TOOL_CATALOG,
        new_turn,
        feed=AcpLiveFeed(hub, channel, mapper, settings, gates=gate_mapper),
        journal=journal,
        version=__version__,
        new_id=lambda: str(uuid4()),
        bootstrap=bootstrap,
        # A session's folder matches its project's repository in another case only where the
        # folder's own volume folds case (asked of the volume, never assumed from the platform).
        fold_case=fold_case,
    )


# Re-exported for the same reason `application/ports.py` re-exports the
# interfaces package: the seam moved, the import path should not break.
__all__ = [
    "DesignProvider",
    "VisualInventoryProducer",
]
