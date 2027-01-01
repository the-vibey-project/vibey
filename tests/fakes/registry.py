# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which fake stands in for which port (#401). Data only.

Every Protocol the application layer declares is in exactly one of `REGISTRY` (it has a fake),
`EXEMPT` (it needs none, with the reason) or `PENDING` (the lane that owes one). Keys are
`<context>.<name>`, because a name can repeat across contexts. `test_port_parity.py` holds
this to the source tree: a new port fails there until it is entered here.
"""

import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from functools import partial
from pathlib import Path
from uuid import uuid4

from tests.fakes.app import InMemoryResourcesFactory
from tests.fakes.build import (
    InMemoryIntegrationBranch,
    InMemoryIntegrationLock,
    InMemoryWorktrees,
    RecordingProvisioner,
    RecordingWakeLock,
    ScriptedCheckoutServices,
    ScriptedCheckoutSetup,
    ScriptedGatePrograms,
    ScriptedGateRunner,
    ScriptedSkillsContext,
)
from tests.fakes.cli import FakePostgresLocalService, FakeSigtermLatch, RecordingTuiApp
from tests.fakes.corpus import (
    InMemoryCorpus,
    InMemoryCorpusRefreshRecord,
    InMemoryDumpSource,
)
from tests.fakes.database_engines import InMemoryDatabaseEngines
from tests.fakes.deploy import FaultyCloudClient, InMemoryDeploymentStateStore
from tests.fakes.design import (
    InMemoryDesignSpecRepository,
    ScriptedContextualResearchProvider,
    ScriptedQuestionProvider,
    ScriptedResearchProvider,
    ScriptedSpecSynthesizer,
)
from tests.fakes.encyclopaedia import FakeCorpusSource
from tests.fakes.engines import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    FixedEvidenceWeights,
    RecordingModelTurns,
    RecordingPreflightHealthService,
    ScriptedBoundedLoop,
    ScriptedFeasibilityEvaluator,
    ScriptedFeasibilityProbe,
    StaticEngineProvider,
)
from tests.fakes.eternity_gate import InMemoryEternityGate
from tests.fakes.eternity_recorder import InMemoryEternityRecorder
from tests.fakes.forge_records import InMemoryForgeRecordSink
from tests.fakes.gpu import FixedGpuProbe
from tests.fakes.harness_amqp import InMemoryHarnessTopology
from tests.fakes.harness_client import ScriptedHarnessClient
from tests.fakes.harness_composition import InMemoryHarnessComposition
from tests.fakes.harness_environment import ScriptedDatabaseVersionReader
from tests.fakes.harness_executor import FixedMachineLoadReader
from tests.fakes.harness_fakes import (
    InMemoryAtomicFile,
    InMemoryCoverageDataKeeper,
    InMemoryMachineLock,
    InMemoryTestRunStore,
    RecordingSupervisorSpawner,
    ScriptedCoverageGates,
    ScriptedEnvironmentProbe,
    ScriptedTestRunExecutor,
    ScriptedTreeDigest,
)
from tests.fakes.harness_instance import ScriptedHarnessInstance
from tests.fakes.harness_requests import FixedRequestBuilder, ScriptedFastPath
from tests.fakes.http import InMemoryHttpServer, ScriptedOllamaTransport
from tests.fakes.hub_stores import InMemoryAcpSessionRepository
from tests.fakes.k8s import InMemoryAppsApi
from tests.fakes.ledger import InMemoryHandoffStore, LedgerViews
from tests.fakes.ledger_publication import (
    InMemoryLedgerSearch,
    InMemoryShardStore,
    InMemorySiteWriter,
)
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.ledger_rotation import RotationWorld
from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.fakes.local_stack import FakeLocalStackFactory
from tests.fakes.loops import (
    FakeControlConsumer,
    FakeDeadLetterReplier,
    FakeLocalRun,
    FakeLocalRunExecutor,
    FakeLoopRouter,
    FakeLoopServiceProcess,
    FakeMeasuredResidencyBounds,
    FakeModelRuntime,
    FakeOllamaJsonTransport,
    FakeProbeConsumer,
    FakeResidentScheduler,
    FakeSeatHost,
    InMemoryLoopCursorStore,
    InMemoryLoopMeasurementLog,
    InMemoryRouteStore,
    InMemoryRunResultStore,
    InMemoryWorktreeFence,
)
from tests.fakes.measurement import (
    InMemoryFleetLedgerProject,
    InMemoryMeasurements,
    ScriptedMeasurementSource,
)
from tests.fakes.observability import (
    InMemoryTelemetryMetrics,
    InMemoryTelemetryTracer,
    RecordedSpan,
    RecordingLogger,
    RecordingLogScope,
    RecordingNotificationSink,
)
from tests.fakes.orm import FakeOrm
from tests.fakes.process import (
    FakeExecutableLocator,
    FakeInterpreterPrefix,
    RecordingProcessGroupKiller,
    ScriptedCommandExecutor,
    ScriptedProcess,
    ScriptedProcessSpawner,
    ScriptedSyncCommandRunner,
)
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import (
    FakeHumanGateRepository,
    FakeJobHandlerFactory,
    FakeJobRepository,
    InMemoryJobReadyNotifier,
    InMemoryJobWakeupOpener,
    RecordingQueueConsumerControl,
    ScriptedJobHandler,
)
from tests.fakes.qwenloop import (
    ScriptedGithub,
    ScriptedGitWorktree,
    ScriptedGuttedFileGuard,
    ScriptedInferenceServer,
)
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from tests.fakes.runners import (
    FakeSleeper,
    InMemoryControlChannel,
    InMemoryRunStateStore,
    InMemorySessionLock,
    InMemoryStateBus,
    RecordingStreamUi,
)
from tests.fakes.skip_store import InMemorySkipStore
from tests.fakes.sockets import InMemoryPinnedConnections, InMemoryRedis, StaticResolver
from tests.fakes.sovereign_chat import InMemoryRoutedChatRecorder, InMemorySovereignChat
from tests.fakes.surface_lanes import RecordingLatencyRecorder, RecordingSurfaceLaneClient
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from tests.fakes.visual import InMemoryVisualInventoryRepository
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.models.skills_context_result import SkillsContextResult
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_plan_review_handler import BuildPlanReviewHandler
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.corpus_refresher import CorpusRefresher
from vibey.application.engine.services.corpus_shadow_recorder import CorpusShadowRecorder
from vibey.application.engine.services.engine_selection_recorder import EngineSelectionRecorder
from vibey.application.engine.services.interfaces.acp_session_repository_interface import (
    AcpSessionRepositoryInterface,
)
from vibey.application.engine.services.interfaces.automated_review_runner_interface import (
    AutomatedReviewRunnerInterface,
)
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.budget_source_interface import (
    BudgetSourceInterface,
)
from vibey.application.engine.services.interfaces.build_ledger_interface import (
    BuildLedgerInterface,
)
from vibey.application.engine.services.interfaces.build_plan_review_handler_interface import (
    BuildPlanReviewHandlerInterface,
)
from vibey.application.engine.services.interfaces.build_provisioner_interface import (
    BuildProvisionerInterface,
)
from vibey.application.engine.services.interfaces.build_worktrees_interface import (
    BuildWorktreesInterface,
)
from vibey.application.engine.services.interfaces.bus_inspector_port_interface import (
    BusInspectorPortInterface,
)
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.checkout_services_interface import (
    CheckoutServicesInterface,
)
from vibey.application.engine.services.interfaces.checkout_setup_interface import (
    CheckoutSetupInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import (
    ClockInterface,
)
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.contextual_research_provider_interface import (
    ContextualResearchProviderInterface,
)
from vibey.application.engine.services.interfaces.corpus_interface import CorpusInterface
from vibey.application.engine.services.interfaces.corpus_meter_interface import CorpusMeterInterface
from vibey.application.engine.services.interfaces.corpus_packet_source_interface import (
    CorpusPacketSourceInterface,
)
from vibey.application.engine.services.interfaces.corpus_refresh_record_interface import (
    CorpusRefreshRecordInterface,
)
from vibey.application.engine.services.interfaces.corpus_refresher_interface import (
    CorpusRefresherInterface,
)
from vibey.application.engine.services.interfaces.corpus_shadow_recorder_interface import (
    CorpusShadowRecorderInterface,
)
from vibey.application.engine.services.interfaces.deployment_consent_store_interface import (
    DeploymentConsentStoreInterface,
)
from vibey.application.engine.services.interfaces.deployment_spec_store_interface import (
    DeploymentSpecStoreInterface,
)
from vibey.application.engine.services.interfaces.deployment_start_store_interface import (
    DeploymentStartStoreInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_provider_interface import (
    DesignProviderInterface,
)
from vibey.application.engine.services.interfaces.design_question_provider_interface import (
    DesignQuestionProviderInterface,
)
from vibey.application.engine.services.interfaces.design_skip_store_interface import (
    DesignSkipStoreInterface,
)
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.dump_source_interface import DumpSourceInterface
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
from vibey.application.engine.services.interfaces.engine_provider_interface import (
    EngineProviderInterface,
)
from vibey.application.engine.services.interfaces.engine_selection_recorder_interface import (
    EngineSelectionRecorderInterface,
)
from vibey.application.engine.services.interfaces.eternity_gate_interface import (
    EternityGateInterface,
)
from vibey.application.engine.services.interfaces.eternity_recorder_interface import (
    EternityRecorderInterface,
)
from vibey.application.engine.services.interfaces.evidence_weights_deriver_interface import (
    EvidenceWeightsDeriverInterface,
)
from vibey.application.engine.services.interfaces.failover_event_store_interface import (
    FailoverEventStoreInterface,
)
from vibey.application.engine.services.interfaces.feasibility_probe_interface import (
    FeasibilityProbeInterface,
)
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.forge_record_sink_interface import (
    ForgeRecordSinkInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)
from vibey.application.engine.services.interfaces.gate_programs_interface import (
    GateProgramsInterface,
)
from vibey.application.engine.services.interfaces.gate_runner_interface import (
    GateRunnerInterface,
)
from vibey.application.engine.services.interfaces.handoff_store_interface import (
    HandoffStoreInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.integration_branch_interface import (
    IntegrationBranchInterface,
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
from vibey.application.engine.services.interfaces.job_handler_factory_interface import (
    JobHandlerFactoryInterface,
)
from vibey.application.engine.services.interfaces.job_handler_interface import (
    JobHandlerInterface,
)
from vibey.application.engine.services.interfaces.job_priority_store_interface import (
    JobPriorityStoreInterface,
)
from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_archive_store_interface import (
    LedgerArchiveStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.ledger_rotation_record_interface import (
    LedgerRotationRecordInterface,
)
from vibey.application.engine.services.interfaces.ledger_sealer_interface import (
    LedgerSealerInterface,
)
from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_writer_interface import (
    LedgerSiteWriterInterface,
)
from vibey.application.engine.services.interfaces.ledger_storage_interface import (
    LedgerStorageInterface,
)
from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.application.engine.services.interfaces.log_correlation_scope_interface import (
    LogCorrelationScopeInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import (
    LoggerInterface,
)
from vibey.application.engine.services.interfaces.login_refresher_interface import (
    LoginRefresherInterface,
)
from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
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
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import (
    PhaseLedgerInterface,
)
from vibey.application.engine.services.interfaces.preflight_health_service_interface import (
    PreflightHealthServiceInterface,
)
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
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.application.engine.services.interfaces.queue_consumer_control_interface import (
    QueueConsumerControlInterface,
)
from vibey.application.engine.services.interfaces.queue_reap_store_interface import (
    QueueReapStoreInterface,
)
from vibey.application.engine.services.interfaces.research_provider_interface import (
    ResearchProviderInterface,
)
from vibey.application.engine.services.interfaces.review_artifact_writer_interface import (
    ReviewArtifactWriterInterface,
)
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)
from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)
from vibey.application.engine.services.interfaces.routed_chat_recorder_interface import (
    RoutedChatRecorderInterface,
)
from vibey.application.engine.services.interfaces.run_feasibility_evaluator_interface import (
    RunFeasibilityEvaluatorInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.application.engine.services.interfaces.segment_deep_verifier_interface import (
    SegmentDeepVerifierInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.skills_context_compiler_interface import (
    SkillsContextCompilerInterface,
)
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.application.engine.services.interfaces.sovereign_chat_port_interface import (
    SovereignChatPortInterface,
)
from vibey.application.engine.services.interfaces.spec_synthesizer_interface import (
    SpecSynthesizerInterface,
)
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.application.engine.services.interfaces.telemetry_span_interface import (
    TelemetrySpanInterface,
)
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.application.engine.services.interfaces.ultra_control_store_interface import (
    UltraControlStoreInterface,
)
from vibey.application.engine.services.interfaces.verify_worktrees_interface import (
    VerifyWorktreesInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
    VisualInventoryProducerInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.interfaces.wake_lock_interface import WakeLockInterface
from vibey.application.engine.services.interfaces.web_audit_port_interface import (
    WebAuditPortInterface,
)
from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
    WorkPlanProducerInterface,
)
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.application.engine.services.ledger_storage import LedgerStorage
from vibey.application.engine.services.login_refresher import LoginRefresher
from vibey.application.explorer.services.interfaces.skip_store_interface import SkipStoreInterface
from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.application.runners.services.interfaces.clock_interface import (
    ClockInterface as RunnerClockInterface,
)
from vibey.application.runners.services.interfaces.control_inbox_interface import (
    ControlInboxInterface as RunnerControlInboxInterface,
)
from vibey.application.runners.services.interfaces.logger_interface import (
    LoggerInterface as RunnerLoggerInterface,
)
from vibey.application.runners.services.interfaces.run_control_interface import (
    RunControlInterface as RunnerRunControlInterface,
)
from vibey.application.runners.services.interfaces.run_state_store_interface import (
    RunStateStoreInterface as RunnerRunStateStoreInterface,
)
from vibey.application.runners.services.interfaces.session_lock_interface import (
    SessionLockInterface as RunnerSessionLockInterface,
)
from vibey.application.runners.services.interfaces.sleeper_interface import (
    SleeperInterface as RunnerSleeperInterface,
)
from vibey.application.runners.services.interfaces.state_bus_interface import (
    StateBusInterface as RunnerStateBusInterface,
)
from vibey.application.runners.services.interfaces.stream_ui_interface import (
    StreamUiInterface as RunnerStreamUiInterface,
)
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)
from vibey.bootstrap.engine.services.interfaces.resources_factory_interface import (
    ResourcesFactoryInterface,
)
from vibey.cli.engine.services.interfaces.runnable_app_interface import RunnableAppInterface
from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.repositories.blob_ledger_archive import BlobLedgerArchive
from vibey.infrastructure.engine.repositories.in_memory_cache import InMemoryCache
from vibey.infrastructure.engine.repositories.in_memory_config_store import InMemoryConfigStore
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.loop_cursor_store_interface import (
    LoopCursorStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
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
from vibey.infrastructure.engine.repositories.interfaces.route_store_interface import (
    RouteStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.run_result_store_interface import (
    RunResultStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.worktree_fence_interface import (
    WorktreeFenceInterface,
)
from vibey.infrastructure.engine.services.cache_lane_handler import CacheLaneHandler
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_files import InMemoryFiles
from vibey.infrastructure.engine.services.in_memory_loop_routing import InMemoryLoopRouting
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_routed_adapter_binder import (
    InMemoryRoutedAdapterBinder,
)
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.interfaces.address_resolver_interface import (
    AddressResolverInterface,
)
from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.atomic_file_interface import (
    AtomicFileInterface,
)
from vibey.infrastructure.engine.services.interfaces.bounded_claude_loop_interface import (
    BoundedClaudeLoopInterface,
)
from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
    CacheLaneHandlerInterface,
)
from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
    CloudClientSelectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.contained_command_executor_interface import (
    ContainedCommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.control_consumer_interface import (
    ControlConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.coverage_data_keeper_interface import (
    CoverageDataKeeperInterface,
)
from vibey.infrastructure.engine.services.interfaces.coverage_gates_interface import (
    CoverageGatesInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_version_reader_interface import (
    DatabaseVersionReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.dead_letter_replier_interface import (
    DeadLetterReplierInterface,
)
from vibey.infrastructure.engine.services.interfaces.direct_surface_factory_interface import (
    DirectSurfaceFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.environment_probe_interface import (
    EnvironmentProbeInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.harness_client_interface import (
    HarnessClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
    HarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.interfaces.interpreter_prefix_interface import (
    InterpreterPrefixInterface,
)
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_executor_interface import (
    LocalRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_interface import LocalRunInterface
from vibey.infrastructure.engine.services.interfaces.loop_router_interface import (
    LoopRouterInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_service_process_interface import (
    LoopServiceProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.machine_load_reader_interface import (
    MachineLoadReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.interfaces.measured_residency_bounds_interface import (
    MeasuredResidencyBoundsInterface,
)
from vibey.infrastructure.engine.services.interfaces.model_runtime_interface import (
    ModelRuntimeInterface,
)
from vibey.infrastructure.engine.services.interfaces.model_turn_recorder_interface import (
    ModelTurnRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_json_transport_interface import (
    OllamaJsonTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.pairing_ledger_interface import (
    PairingLedgerInterface,
)
from vibey.infrastructure.engine.services.interfaces.pinned_connection_factory_interface import (
    PinnedConnectionFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_cache_interface import (
    ProbeCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_consumer_interface import (
    ProbeConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_group_killer_interface import (
    ProcessGroupKillerInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_blob_interface import (
    QueuedBlobInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_cache_interface import (
    QueuedCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_config_store_interface import (
    QueuedConfigStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_docs_interface import (
    QueuedDocsInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_email_interface import (
    QueuedEmailInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_files_interface import (
    QueuedFilesInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_messaging_interface import (
    QueuedMessagingInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_secrets_interface import (
    QueuedSecretsInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_siem_interface import (
    QueuedSiemInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_sms_interface import (
    QueuedSmsInterface,
)
from vibey.infrastructure.engine.services.interfaces.queued_tracker_interface import (
    QueuedTrackerInterface,
)
from vibey.infrastructure.engine.services.interfaces.resident_seat_scheduler_interface import (
    ResidentSeatSchedulerInterface,
)
from vibey.infrastructure.engine.services.interfaces.reuse_fast_path_interface import (
    ReuseFastPathInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_backlog_interface import (
    SeatBacklogInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import SeatHostInterface
from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
    SocketConnectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.stream_connector_interface import (
    StreamConnectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.supervisor_spawner_interface import (
    SupervisorSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_dead_letter_reconciler_interface import (
    SurfaceDeadLetterReconcilerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_failure_policy_interface import (
    SurfaceFailurePolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_guarded_executor_interface import (
    SurfaceGuardedExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_host_interface import (
    SurfaceLaneHostInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_meter_interface import (
    SurfaceLaneMeterInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
    SurfaceLaneTopologyInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_reply_router_interface import (
    SurfaceReplyRouterInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_request_dispatcher_interface import (
    SurfaceRequestDispatcherInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_requeuer_interface import (
    SurfaceRequeuerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_text_answer_interface import (
    SurfaceTextAnswerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_transport_selector_interface import (
    SurfaceTransportSelectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
    SyncCommandRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.sysfs_gpu_probe_interface import (
    SysfsGpuProbeInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_request_builder_interface import (
    TestHarnessRequestBuilderInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_executor_interface import (
    TestHarnessRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_topology_interface import (
    TestHarnessTopologyInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import UrlOpenerInterface
from vibey.infrastructure.engine.services.interfaces.working_tree_digest_interface import (
    WorkingTreeDigestInterface,
)
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.probe_cache import ProbeCache
from vibey.infrastructure.engine.services.queued_blob import QueuedBlob
from vibey.infrastructure.engine.services.queued_cache import QueuedCache
from vibey.infrastructure.engine.services.queued_config_store import QueuedConfigStore
from vibey.infrastructure.engine.services.queued_docs import QueuedDocs
from vibey.infrastructure.engine.services.queued_email import QueuedEmail
from vibey.infrastructure.engine.services.queued_files import QueuedFiles
from vibey.infrastructure.engine.services.queued_messaging import QueuedMessaging
from vibey.infrastructure.engine.services.queued_secrets import QueuedSecrets
from vibey.infrastructure.engine.services.queued_siem import QueuedSiem
from vibey.infrastructure.engine.services.queued_sms import QueuedSms
from vibey.infrastructure.engine.services.queued_tracker import QueuedTracker
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)
from vibey.infrastructure.engine.services.seat_backlog import SeatBacklog
from vibey.infrastructure.engine.services.segment_deep_verifier import SegmentDeepVerifier
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_dead_letter_reconciler import (
    SurfaceDeadLetterReconciler,
)
from vibey.infrastructure.engine.services.surface_failure_policy import SurfaceFailurePolicy
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_lane_host import SurfaceLaneHost
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import SurfaceOperationHandler
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter
from vibey.infrastructure.engine.services.surface_request_dispatcher import (
    SurfaceRequestDispatcher,
)
from vibey.infrastructure.engine.services.surface_requeuer import SurfaceRequeuer
from vibey.infrastructure.engine.services.surface_text_answer import SurfaceTextAnswer
from vibey.infrastructure.engine.services.surface_transport_selector import (
    SurfaceTransportSelector,
)
from vibey.infrastructure.qwenloop.services.interfaces.git_worktree_interface import (
    GitWorktreeInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.github_interface import GithubInterface
from vibey.infrastructure.qwenloop.services.interfaces.gutted_file_guard_interface import (
    GuttedFileGuardInterface,
)


class ExemptReason(StrEnum):
    VALUE_CONTRACT = "the Protocol describes a record, not a service"
    CLASS_CONTRACT = "a mirror of one application class that the tests use as it is"
    PURE_POLICY = "the real implementation does no I/O, so the tests use it"


@dataclass(frozen=True)
class FakeRegistration:
    port: type
    build: Callable[[], object]
    note: str = ""


def _corpus_shadow_recorder() -> CorpusShadowRecorder:
    return CorpusShadowRecorder(
        ledger=LedgerViews.design(InMemoryLedgerRepository()),
        source=FakeCorpusSource(),
        clock=FakeClock(),
        config=CorpusConfig(),
    )


def _selection_recorder() -> EngineSelectionRecorder:
    return EngineSelectionRecorder(
        ledger=LedgerViews.review(InMemoryLedgerRepository()), pool=frozenset()
    )


def _ledger_storage() -> LedgerStorage:
    return LedgerStorage(
        ledger=InMemoryLedgerRepository(),
        segments=FaultableLedgerSegmentStore(),
        archive=BlobLedgerArchive(InMemoryBlob()),
        verifier=SegmentDeepVerifier(),
    )


def _login_refresher() -> LoginRefresher:
    return LoginRefresher(
        health=RecordingPreflightHealthService(),
        adapters={},
        pool=frozenset(),
        local_engines=(),
        clock=FakeClock(),
        refresh_after=timedelta(hours=1),
        recheck_every=timedelta(minutes=5),
        preflight_timeout=1.0,
    )


def _local_run() -> FakeLocalRun:
    at = datetime(2026, 1, 1, tzinfo=UTC)
    return FakeLocalRun(
        RunRequest(
            run_id=uuid4(),
            loop_id=Loop.SOVEREIGNLOOP,
            engine_id=EngineId.GPTOSSLOOP.value,
            route_id=None,
            model_pin=None,
            purpose=RunPurpose.RUN,
            args=("run", "plan.md"),
            cwd="/tmp",  # nosec B108 -- never touched; the fake spawns nothing
            run_dir=None,
            supersedes=None,
            deadline_seconds=60,
            start_by=at,
            capture_output=False,
            requested_at=at,
            caller="test",
        )
    )


def _scripted_engine() -> ScriptedEngine:
    return ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP],
        base_dir=Path(tempfile.mkdtemp(prefix="vibey-fake-engine-")),
    )


def _dump_source() -> InMemoryDumpSource:
    return InMemoryDumpSource(DumpRelease("test-corpus", date(2026, 12, 1), "sha256:new"))


def _corpus_meter() -> CorpusMeter:
    return CorpusMeter(InMemoryMeasurements(), FakeClock())


def _corpus_refresher() -> CorpusRefresher:
    return CorpusRefresher(
        _dump_source(), InMemoryCorpus(), InMemoryCorpusRefreshRecord(), _corpus_meter()
    )


REGISTRY: tuple[FakeRegistration, ...] = (
    FakeRegistration(port=CorpusPacketSourceInterface, build=FakeCorpusSource),
    FakeRegistration(
        port=CorpusShadowRecorderInterface,
        build=_corpus_shadow_recorder,
        note="the real recorder over the corpus and ledger fakes",
    ),
    FakeRegistration(
        port=EngineSelectionRecorderInterface,
        build=_selection_recorder,
        note="the real recorder over InMemoryLedgerRepository",
    ),
    FakeRegistration(
        port=LedgerArchiveStoreInterface,
        build=lambda: BlobLedgerArchive(InMemoryBlob()),
        note="the real archive over InMemoryBlob",
    ),
    FakeRegistration(
        port=LedgerStorageInterface,
        build=_ledger_storage,
        note="the real storage verbs over the ledger, segment and blob fakes",
    ),
    FakeRegistration(
        port=LoginRefresherInterface,
        build=_login_refresher,
        note="the real refresher with an empty pool",
    ),
    FakeRegistration(
        port=SegmentDeepVerifierInterface,
        build=SegmentDeepVerifier,
        note="the real verifier: it only decompresses bytes it is handed",
    ),
    FakeRegistration(port=DumpSourceInterface, build=_dump_source),
    FakeRegistration(port=CorpusInterface, build=InMemoryCorpus),
    FakeRegistration(port=CorpusRefreshRecordInterface, build=InMemoryCorpusRefreshRecord),
    FakeRegistration(
        port=CorpusMeterInterface,
        build=_corpus_meter,
        note="the real meter over InMemoryMeasurements and FakeClock",
    ),
    FakeRegistration(
        port=CorpusRefresherInterface,
        build=_corpus_refresher,
        note="the real refresher over the corpus fakes",
    ),
    FakeRegistration(port=MeasuredResidencyBoundsInterface, build=FakeMeasuredResidencyBounds),
    FakeRegistration(
        port=SeatBacklogInterface,
        build=SeatBacklog,
        note="production in-memory: the backlog lives in memory by design (ADR-0046)",
    ),
    FakeRegistration(port=ResidentSeatSchedulerInterface, build=FakeResidentScheduler),
    FakeRegistration(port=ModelRuntimeInterface, build=FakeModelRuntime),
    FakeRegistration(port=OllamaJsonTransportInterface, build=FakeOllamaJsonTransport),
    FakeRegistration(port=WorktreeFenceInterface, build=InMemoryWorktreeFence),
    FakeRegistration(port=SeatHostInterface, build=FakeSeatHost),
    FakeRegistration(port=LoopRouterInterface, build=FakeLoopRouter),
    FakeRegistration(port=LoopServiceProcessInterface, build=FakeLoopServiceProcess),
    FakeRegistration(
        port=ProbeCacheInterface,
        build=ProbeCache,
        note="production in-memory: a fresh process has probed nothing yet (ADR-0046 §4)",
    ),
    FakeRegistration(port=ProbeConsumerInterface, build=FakeProbeConsumer),
    FakeRegistration(port=DeadLetterReplierInterface, build=FakeDeadLetterReplier),
    FakeRegistration(port=ControlConsumerInterface, build=FakeControlConsumer),
    FakeRegistration(port=LocalRunInterface, build=_local_run),
    FakeRegistration(port=LocalRunExecutorInterface, build=FakeLocalRunExecutor),
    FakeRegistration(port=RouteStoreInterface, build=InMemoryRouteStore),
    FakeRegistration(port=LoopCursorStoreInterface, build=InMemoryLoopCursorStore),
    FakeRegistration(port=RunResultStoreInterface, build=InMemoryRunResultStore),
    FakeRegistration(port=LoopMeasurementLogInterface, build=InMemoryLoopMeasurementLog),
    FakeRegistration(
        port=LoopRoutingPortInterface,
        build=partial(InMemoryLoopRouting, {}),
        note="scripted RunRouted per loop",
    ),
    FakeRegistration(
        port=RoutedAdapterBinderInterface,
        build=partial(InMemoryRoutedAdapterBinder, {}),
        note="scripted adapter per routed engine",
    ),
    FakeRegistration(port=SkipStoreInterface, build=InMemorySkipStore),
    FakeRegistration(port=EternityGateInterface, build=InMemoryEternityGate),
    FakeRegistration(port=EternityRecorderInterface, build=InMemoryEternityRecorder),
    FakeRegistration(
        port=SovereignChatPortInterface, build=partial(InMemorySovereignChat, [{"ok": True}])
    ),
    FakeRegistration(port=RoutedChatRecorderInterface, build=InMemoryRoutedChatRecorder),
    FakeRegistration(
        port=TestHarnessTopologyInterface,
        build=InMemoryHarnessTopology,
        note="the real topology over InMemoryAmqpClient (A2)",
    ),
    FakeRegistration(
        port=AmqpClientInterface,
        build=InMemoryAmqpClient,
        note="the family's in-memory broker (rmq-r04; amendment A4)",
    ),
    FakeRegistration(
        port=SovereignChatPortInterface, build=partial(InMemorySovereignChat, [{"ok": True}])
    ),
    FakeRegistration(port=RoutedChatRecorderInterface, build=InMemoryRoutedChatRecorder),
    FakeRegistration(port=RunnerClockInterface, build=FakeClock),
    FakeRegistration(port=RunnerControlInboxInterface, build=InMemoryControlChannel),
    FakeRegistration(port=RunnerLoggerInterface, build=RecordingLogger),
    FakeRegistration(port=RunnerRunControlInterface, build=InMemoryControlChannel),
    FakeRegistration(port=RunnerRunStateStoreInterface, build=InMemoryRunStateStore),
    FakeRegistration(port=RunnerSessionLockInterface, build=InMemorySessionLock),
    FakeRegistration(port=RunnerSleeperInterface, build=FakeSleeper),
    FakeRegistration(port=RunnerStateBusInterface, build=InMemoryStateBus),
    FakeRegistration(port=RunnerStreamUiInterface, build=RecordingStreamUi),
    FakeRegistration(port=ForgeRecordSinkInterface, build=InMemoryForgeRecordSink),
    FakeRegistration(port=MeasurementPortInterface, build=InMemoryMeasurements),
    FakeRegistration(port=FleetLedgerProjectInterface, build=InMemoryFleetLedgerProject),
    FakeRegistration(port=LedgerSegmentStoreInterface, build=FaultableLedgerSegmentStore),
    FakeRegistration(
        port=LedgerRotationRecordInterface, build=lambda: RotationWorld({}, rows=0).record
    ),
    FakeRegistration(
        port=LedgerSealerInterface,
        build=lambda: RotationWorld({}, rows=0).sealer(),
        note="the real sealer over the in-memory ledger and segment store",
    ),
    FakeRegistration(
        port=MeasurementSourceInterface, build=partial(ScriptedMeasurementSource, "scripted")
    ),
    FakeRegistration(
        port=GateNoticeStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().gate_notice_store,
    ),
    FakeRegistration(
        port=JobFailureHistoryInterface, build=lambda: InMemoryResourcesFactory.wired().job_failures
    ),
    FakeRegistration(
        port=JobPriorityStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().job_priorities,
    ),
    FakeRegistration(
        port=ProjectBudgetStoreInterface, build=lambda: InMemoryResourcesFactory.wired().budgets
    ),
    FakeRegistration(
        port=ProjectConfigStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().settings_store,
    ),
    FakeRegistration(
        port=ProjectAbandonmentStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().abandonments,
    ),
    FakeRegistration(
        port=DeploymentStartStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().deployment_starts,
    ),
    FakeRegistration(
        port=DesignSkipStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().design_skips,
    ),
    FakeRegistration(
        port=UltraControlStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().ultra_controls,
    ),
    FakeRegistration(
        port=QueueReapStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().queue_reap_store,
    ),
    FakeRegistration(
        port=EngineDispatchStorePortInterface,
        build=lambda: InMemoryResourcesFactory.wired().engine_dispatch_store,
    ),
    FakeRegistration(
        port=FailoverEventStoreInterface,
        build=lambda: InMemoryResourcesFactory.wired().failover_store,
    ),
    FakeRegistration(
        port=PairingLedgerInterface, build=lambda: InMemoryResourcesFactory.wired().pairing_ledger
    ),
    FakeRegistration(port=AcpSessionRepositoryInterface, build=InMemoryAcpSessionRepository),
    FakeRegistration(port=InferenceServerInterface, build=ScriptedInferenceServer),
    FakeRegistration(port=QueueConsumerControlInterface, build=RecordingQueueConsumerControl),
    FakeRegistration(port=GitWorktreeInterface, build=ScriptedGitWorktree),
    FakeRegistration(port=GuttedFileGuardInterface, build=ScriptedGuttedFileGuard),
    FakeRegistration(port=GithubInterface, build=ScriptedGithub),
    FakeRegistration(
        port=WebAuditPortInterface, build=lambda: InMemoryResourcesFactory.wired().web_audit
    ),
    FakeRegistration(port=ResourcesFactoryInterface, build=InMemoryResourcesFactory),
    FakeRegistration(port=JobRepositoryInterface, build=FakeJobRepository),
    FakeRegistration(port=ClockInterface, build=FakeClock),
    FakeRegistration(port=LoggerInterface, build=RecordingLogger),
    FakeRegistration(port=LogCorrelationScopeInterface, build=RecordingLogScope),
    FakeRegistration(port=NotificationSinkInterface, build=RecordingNotificationSink),
    FakeRegistration(port=TelemetryMetricsInterface, build=InMemoryTelemetryMetrics),
    FakeRegistration(port=TelemetrySpanInterface, build=lambda: RecordedSpan("job")),
    FakeRegistration(port=TelemetryTracerInterface, build=InMemoryTelemetryTracer),
    FakeRegistration(port=JobReadyNotifierInterface, build=InMemoryJobReadyNotifier),
    FakeRegistration(port=JobHandlerInterface, build=lambda: ScriptedJobHandler(Success())),
    FakeRegistration(port=JobHandlerFactoryInterface, build=lambda: FakeJobHandlerFactory({})),
    FakeRegistration(
        port=JobWakeupOpenerInterface,
        build=lambda: InMemoryJobWakeupOpener(InMemoryJobReadyNotifier()),
    ),
    FakeRegistration(
        port=CloudClientSelectorInterface,
        build=CloudClientSelector,
        note="the real selector is its own fake: it holds a class map and runs nothing until "
        "select(); tests script its executor= seam",
    ),
    FakeRegistration(port=HumanGateRepositoryInterface, build=FakeHumanGateRepository),
    FakeRegistration(port=EngineHealthRepositoryInterface, build=FakeEngineHealthRepository),
    FakeRegistration(port=RotationCursorRepositoryInterface, build=FakeRotationCursorRepository),
    FakeRegistration(port=PostgresLedgerRepositoryInterface, build=InMemoryLedgerRepository),
    FakeRegistration(port=LedgerReaderInterface, build=InMemoryLedgerRepository),
    FakeRegistration(port=EvidenceWeightsDeriverInterface, build=FixedEvidenceWeights),
    FakeRegistration(port=HandoffStoreInterface, build=InMemoryHandoffStore),
    FakeRegistration(
        port=LedgerSearchInterface,
        build=lambda: InMemoryLedgerSearch(InMemoryLedgerRepository()),
    ),
    FakeRegistration(port=LedgerShardStoreInterface, build=InMemoryShardStore),
    FakeRegistration(port=LedgerSiteWriterInterface, build=InMemorySiteWriter),
    FakeRegistration(
        port=BuildLedgerInterface, build=lambda: LedgerViews.build(InMemoryLedgerRepository())
    ),
    FakeRegistration(
        port=DesignLedgerInterface, build=lambda: LedgerViews.design(InMemoryLedgerRepository())
    ),
    FakeRegistration(
        port=PhaseLedgerInterface, build=lambda: LedgerViews.review(InMemoryLedgerRepository())
    ),
    FakeRegistration(port=CommandExecutorInterface, build=ScriptedCommandExecutor),
    FakeRegistration(port=ContainedCommandExecutorInterface, build=ScriptedCommandExecutor),
    FakeRegistration(port=BoundedClaudeLoopInterface, build=partial(ScriptedBoundedLoop, ())),
    FakeRegistration(port=AsyncioProcessSpawnerInterface, build=lambda: ScriptedProcessSpawner({})),
    FakeRegistration(port=SpawnedProcessInterface, build=ScriptedProcess),
    FakeRegistration(port=ExecutableLocatorInterface, build=lambda: FakeExecutableLocator({})),
    FakeRegistration(port=SyncCommandRunnerInterface, build=ScriptedSyncCommandRunner),
    FakeRegistration(port=PostgresLocalServiceInterface, build=FakePostgresLocalService),
    FakeRegistration(port=SigtermLatchInterface, build=FakeSigtermLatch),
    FakeRegistration(port=RunnableAppInterface, build=RecordingTuiApp),
    FakeRegistration(
        port=InterpreterPrefixInterface, build=lambda: FakeInterpreterPrefix("/venv", "/usr")
    ),
    FakeRegistration(port=ProcessGroupKillerInterface, build=RecordingProcessGroupKiller),
    FakeRegistration(port=UrlOpenerInterface, build=InMemoryHttpServer),
    FakeRegistration(port=OllamaTransportInterface, build=lambda: ScriptedOllamaTransport({})),
    FakeRegistration(port=AddressResolverInterface, build=StaticResolver),
    FakeRegistration(port=PinnedConnectionFactoryInterface, build=InMemoryPinnedConnections),
    FakeRegistration(port=SocketConnectorInterface, build=InMemoryRedis),
    FakeRegistration(
        port=StreamConnectorInterface, build=lambda: InMemoryRedis().stream_connector()
    ),
    FakeRegistration(
        port=SurfaceCallerScopeInterface, build=partial(SurfaceCallerScope, process="test:0")
    ),
    FakeRegistration(
        port=SurfaceReplyRouterInterface,
        build=partial(SurfaceReplyRouter, InMemoryAmqpClient(), logger=RecordingLogger()),
    ),
    FakeRegistration(port=SurfaceFailurePolicyInterface, build=SurfaceFailurePolicy),
    FakeRegistration(
        port=QueuedTrackerInterface, build=partial(QueuedTracker, RecordingSurfaceLaneClient())
    ),
    FakeRegistration(
        port=QueuedDocsInterface, build=partial(QueuedDocs, RecordingSurfaceLaneClient())
    ),
    FakeRegistration(
        port=QueuedConfigStoreInterface,
        build=partial(QueuedConfigStore, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(port=SurfaceTextAnswerInterface, build=SurfaceTextAnswer),
    FakeRegistration(
        port=SurfaceTransportSelectorInterface,
        build=partial(
            SurfaceTransportSelector,
            settings=SurfacesConfig(),
            direct=DirectSurfaceFactory(None),
            bus=InMemoryBus(),
            amqp_url=None,
            lane_client=RecordingSurfaceLaneClient,
            logger=RecordingLogger(),
        ),
    ),
    FakeRegistration(
        port=QueuedBlobInterface,
        build=partial(QueuedBlob, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedCacheInterface,
        build=partial(QueuedCache, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedFilesInterface,
        build=partial(QueuedFiles, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedSecretsInterface,
        build=partial(QueuedSecrets, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedEmailInterface,
        build=partial(QueuedEmail, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedMessagingInterface,
        build=partial(QueuedMessaging, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedSiemInterface,
        build=partial(QueuedSiem, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(
        port=QueuedSmsInterface,
        build=partial(QueuedSms, RecordingSurfaceLaneClient()),
    ),
    FakeRegistration(port=DirectSurfaceFactoryInterface, build=partial(DirectSurfaceFactory, None)),
    FakeRegistration(port=SurfaceLaneClientInterface, build=RecordingSurfaceLaneClient),
    FakeRegistration(port=PostgresOrmInterface, build=FakeOrm),
    FakeRegistration(port=AsyncEngineFactoryInterface, build=InMemoryDatabaseEngines),
    FakeRegistration(
        port=PostgresSurfaceOperationRepositoryInterface, build=InMemorySurfaceOperationRepository
    ),
    FakeRegistration(
        port=PostgresSurfaceDeadLetterRepositoryInterface, build=InMemorySurfaceDeadLetterRepository
    ),
    FakeRegistration(
        port=SurfaceExecutorInterface,
        build=partial(
            SurfaceOperationHandler,
            adapter=InMemoryTracker(),
            settings=SurfacesConfig(),
            clock=FakeClock(),
        ),
    ),
    FakeRegistration(
        port=CacheLaneHandlerInterface,
        build=lambda: CacheLaneHandler(
            cache=PipelinedRedisCache(
                url="redis://fake", connector=InMemoryRedis().stream_connector()
            ),
            settings=SurfacesConfig(),
            clock=FakeClock(),
        ),
    ),
    FakeRegistration(port=LatencyRecorderInterface, build=RecordingLatencyRecorder),
    FakeRegistration(
        port=SurfaceLaneMeterInterface,
        build=partial(
            SurfaceLaneMeter,
            surface=SurfaceName.CACHE,
            instance="fake",
            logger=RecordingLogger(),
            clock=FakeClock(),
            latency=RecordingLatencyRecorder(),
        ),
    ),
    FakeRegistration(
        port=SurfaceRequestDispatcherInterface,
        build=partial(
            SurfaceRequestDispatcher,
            surface=SurfaceName.TRACKER,
            client=InMemoryAmqpClient(),
            names=SurfaceQueueNames(),
            executor=SurfaceOperationHandler(
                adapter=InMemoryTracker(), settings=SurfacesConfig(), clock=FakeClock()
            ),
            guarded=None,
            recorder=SurfaceLedgerRecorder(
                ledger=InMemoryLedgerRepository(None),
                projects=InMemoryProjectRepository(),
                clock=FakeClock(),
                logger=RecordingLogger(),
            ),
            meter=SurfaceLaneMeter(
                surface=SurfaceName.TRACKER,
                instance="fake",
                logger=RecordingLogger(),
                clock=FakeClock(),
                latency=RecordingLatencyRecorder(),
            ),
            clock=FakeClock(),
            logger=RecordingLogger(),
            instance="fake",
            backend="memory",
            started_at=FakeClock().now(),
        ),
    ),
    FakeRegistration(
        port=SurfaceDeadLetterReconcilerInterface,
        build=partial(
            SurfaceDeadLetterReconciler,
            surface=SurfaceName.EMAIL,
            client=InMemoryAmqpClient(),
            names=SurfaceQueueNames(),
            dead_letters=InMemorySurfaceDeadLetterRepository(),
            operations=InMemorySurfaceOperationRepository(),
            recorder=SurfaceLedgerRecorder(
                ledger=InMemoryLedgerRepository(None),
                projects=InMemoryProjectRepository(),
                clock=FakeClock(),
                logger=RecordingLogger(),
            ),
            settings=SurfacesConfig(),
            clock=FakeClock(),
            logger=RecordingLogger(),
            instance="fake",
        ),
    ),
    FakeRegistration(
        port=SurfaceLaneHostInterface,
        build=partial(
            SurfaceLaneHost,
            surface=SurfaceName.TRACKER,
            client=InMemoryAmqpClient(),
            leases=InMemoryAmqpLeases(),
            topology=SurfaceLaneTopology(
                InMemoryAmqpClient(), SurfaceQueueNames(), SurfacesConfig()
            ),
            names=SurfaceQueueNames(),
            dispatcher=SurfaceRequestDispatcher(
                surface=SurfaceName.TRACKER,
                client=InMemoryAmqpClient(),
                names=SurfaceQueueNames(),
                executor=SurfaceOperationHandler(
                    adapter=InMemoryTracker(), settings=SurfacesConfig(), clock=FakeClock()
                ),
                guarded=None,
                recorder=SurfaceLedgerRecorder(
                    ledger=InMemoryLedgerRepository(None),
                    projects=InMemoryProjectRepository(),
                    clock=FakeClock(),
                    logger=RecordingLogger(),
                ),
                meter=SurfaceLaneMeter(
                    surface=SurfaceName.TRACKER,
                    instance="fake",
                    logger=RecordingLogger(),
                    clock=FakeClock(),
                    latency=RecordingLatencyRecorder(),
                ),
                clock=FakeClock(),
                logger=RecordingLogger(),
                instance="fake",
                backend="memory",
                started_at=FakeClock().now(),
            ),
            reconciler=SurfaceDeadLetterReconciler(
                surface=SurfaceName.TRACKER,
                client=InMemoryAmqpClient(),
                names=SurfaceQueueNames(),
                dead_letters=InMemorySurfaceDeadLetterRepository(),
                operations=InMemorySurfaceOperationRepository(),
                recorder=SurfaceLedgerRecorder(
                    ledger=InMemoryLedgerRepository(None),
                    projects=InMemoryProjectRepository(),
                    clock=FakeClock(),
                    logger=RecordingLogger(),
                ),
                settings=SurfacesConfig(),
                clock=FakeClock(),
                logger=RecordingLogger(),
                instance="fake",
            ),
            meter=SurfaceLaneMeter(
                surface=SurfaceName.TRACKER,
                instance="fake",
                logger=RecordingLogger(),
                clock=FakeClock(),
                latency=RecordingLatencyRecorder(),
            ),
            settings=SurfacesConfig(),
            logger=RecordingLogger(),
            backend="InMemoryTracker",
            instance="fake",
        ),
    ),
    FakeRegistration(
        port=SurfaceGuardedExecutorInterface,
        build=partial(
            SurfaceGuardedExecutor,
            operations=InMemorySurfaceOperationRepository(),
            handler=SurfaceOperationHandler(
                adapter=InMemoryDocs(), settings=SurfacesConfig(), clock=FakeClock()
            ),
            instance="fake",
        ),
    ),
    FakeRegistration(
        port=SurfaceLedgerRecorderInterface,
        build=partial(
            SurfaceLedgerRecorder,
            ledger=InMemoryLedgerRepository(None),
            projects=InMemoryProjectRepository(),
            clock=FakeClock(),
            logger=RecordingLogger(),
        ),
    ),
    FakeRegistration(
        port=SurfaceLaneTopologyInterface,
        build=partial(
            SurfaceLaneTopology, InMemoryAmqpClient(), SurfaceQueueNames(), SurfacesConfig()
        ),
    ),
    FakeRegistration(
        port=SurfaceRequeuerInterface,
        build=partial(
            SurfaceRequeuer,
            dead_letters=InMemorySurfaceDeadLetterRepository(),
            client=InMemoryAmqpClient(),
            topology=SurfaceLaneTopology(
                InMemoryAmqpClient(), SurfaceQueueNames(), SurfacesConfig()
            ),
            names=SurfaceQueueNames(),
            settings=SurfacesConfig(),
            recorder=SurfaceLedgerRecorder(
                ledger=InMemoryLedgerRepository(None),
                projects=InMemoryProjectRepository(),
                clock=FakeClock(),
                logger=RecordingLogger(),
            ),
            clock=FakeClock(),
        ),
    ),
    FakeRegistration(port=DesignProviderInterface, build=ScriptedDesignProvider),
    FakeRegistration(port=DesignQuestionProviderInterface, build=ScriptedQuestionProvider),
    FakeRegistration(port=DesignSpecReaderInterface, build=InMemoryDesignSpecRepository),
    FakeRegistration(port=DesignSpecRepositoryInterface, build=InMemoryDesignSpecRepository),
    FakeRegistration(port=ResearchProviderInterface, build=ScriptedResearchProvider),
    FakeRegistration(
        port=ContextualResearchProviderInterface, build=ScriptedContextualResearchProvider
    ),
    FakeRegistration(
        port=SpecSynthesizerInterface,
        build=partial(ScriptedSpecSynthesizer, DesignSpec("", (), (), (), (), "")),
    ),
    FakeRegistration(
        port=BudgetSourceInterface,
        build=partial(LedgerBudgetSource, InMemoryLedgerRepository(None)),
    ),
    FakeRegistration(port=BuildProvisionerInterface, build=RecordingProvisioner),
    FakeRegistration(
        port=BuildWorktreesInterface, build=partial(InMemoryWorktrees, Path("worktrees"))
    ),
    FakeRegistration(
        port=VerifyWorktreesInterface, build=partial(InMemoryWorktrees, Path("worktrees"))
    ),
    FakeRegistration(port=GateRunnerInterface, build=ScriptedGateRunner),
    FakeRegistration(port=CheckoutSetupInterface, build=ScriptedCheckoutSetup),
    FakeRegistration(port=CheckoutServicesInterface, build=ScriptedCheckoutServices),
    FakeRegistration(
        port=BuildPlanReviewHandlerInterface,
        build=lambda: BuildPlanReviewHandler(
            jobs=FakeJobRepository(), gates=FakeHumanGateRepository()
        ),
    ),
    FakeRegistration(port=GateProgramsInterface, build=ScriptedGatePrograms),
    FakeRegistration(
        port=IntegrationBranchInterface,
        build=partial(InMemoryIntegrationBranch, Path("worktrees")),
    ),
    FakeRegistration(port=IntegrationLockInterface, build=InMemoryIntegrationLock),
    FakeRegistration(port=WakeLockInterface, build=RecordingWakeLock),
    FakeRegistration(
        port=SkillsContextCompilerInterface,
        build=partial(ScriptedSkillsContext, SkillsContextResult("off", "ok", "", {})),
    ),
    FakeRegistration(port=WorkPlanProducerInterface, build=ScriptedWorkPlanProducer),
    FakeRegistration(port=AutomatedReviewRunnerInterface, build=ScriptedAutomatedReviewRunner),
    FakeRegistration(
        port=ReviewArtifactWriterInterface,
        build=partial(InMemoryReviewArtifactWriter, InMemoryProjectRepository()),
    ),
    FakeRegistration(port=VisualInventoryProducerInterface, build=ScriptedVisualProvider),
    FakeRegistration(
        port=VisualInventoryRepositoryInterface, build=InMemoryVisualInventoryRepository
    ),
    FakeRegistration(port=CloudClientPortInterface, build=FaultyCloudClient),
    FakeRegistration(
        port=CloudPlanPreviewPortInterface,
        build=FaultyCloudClient,
        note="delegates to InMemoryAzureClientAdapter.preview_plan",
    ),
    FakeRegistration(port=DeploymentSpecStoreInterface, build=InMemoryDeploymentStateStore),
    FakeRegistration(port=DeploymentConsentStoreInterface, build=InMemoryDeploymentStateStore),
    FakeRegistration(port=ProjectRepositoryInterface, build=InMemoryProjectRepository),
    FakeRegistration(port=ProjectStoreInterface, build=InMemoryProjectRepository),
    FakeRegistration(port=ProjectTransitionerInterface, build=InMemoryProjectRepository),
    FakeRegistration(
        port=EngineAdapterInterface,
        build=_scripted_engine,
        note="production in-memory adapter",
    ),
    FakeRegistration(
        port=EngineProviderInterface,
        build=lambda: StaticEngineProvider({EngineId.CLAUDELOOP: _scripted_engine()}),
    ),
    FakeRegistration(port=PreflightHealthServiceInterface, build=RecordingPreflightHealthService),
    FakeRegistration(
        port=RunFeasibilityEvaluatorInterface,
        build=lambda: ScriptedFeasibilityEvaluator(
            FeasibilityAssessment(
                status="unknown",
                blocked_at=None,
                first_repair=None,
                confidence=0.0,
                required=0,
                required_measured=0,
            )
        ),
    ),
    FakeRegistration(
        port=FeasibilityProbeInterface, build=ScriptedFeasibilityProbe, note="scripted readings"
    ),
    FakeRegistration(port=BlobPortInterface, build=InMemoryBlob),
    FakeRegistration(port=BusPortInterface, build=InMemoryBus),
    FakeRegistration(port=BusInspectorPortInterface, build=InMemoryBus),
    FakeRegistration(port=CachePortInterface, build=InMemoryCache),
    FakeRegistration(port=ConfigStorePortInterface, build=InMemoryConfigStore),
    FakeRegistration(port=DocsPortInterface, build=InMemoryDocs),
    FakeRegistration(port=EmailPortInterface, build=InMemoryEmail),
    FakeRegistration(port=FilesPortInterface, build=InMemoryFiles),
    FakeRegistration(port=MessagingPortInterface, build=InMemoryMessaging),
    FakeRegistration(port=SecretsPortInterface, build=InMemorySecrets),
    FakeRegistration(port=SiemPortInterface, build=InMemorySiem),
    FakeRegistration(port=SmsPortInterface, build=InMemorySms),
    FakeRegistration(port=IssueTrackerPortInterface, build=InMemoryTracker),
    FakeRegistration(port=LocalStackFactoryInterface, build=FakeLocalStackFactory),
    FakeRegistration(port=SysfsGpuProbeInterface, build=lambda: FixedGpuProbe((GpuVendor.NONE,))),
    FakeRegistration(port=AmqpClientInterface, build=InMemoryAmqpClient),
    FakeRegistration(port=ModelTurnRecorderInterface, build=RecordingModelTurns),
    FakeRegistration(port=AppsApiInterface, build=InMemoryAppsApi),
    FakeRegistration(
        port=MachineLoadReaderInterface,
        build=FixedMachineLoadReader,
        note="a fixed machine load, counted",
    ),
    FakeRegistration(
        port=DatabaseVersionReaderInterface,
        build=ScriptedDatabaseVersionReader,
        note="a scripted server version",
    ),
    FakeRegistration(
        port=MachineLockInterface,
        build=InMemoryMachineLock,
        note="one lock in memory; `seize` plays another process",
    ),
    FakeRegistration(
        port=WorkingTreeDigestInterface,
        build=ScriptedTreeDigest,
        note="scripted digests per directory",
    ),
    FakeRegistration(
        port=AtomicFileInterface,
        build=InMemoryAtomicFile,
        note="writes kept in a dict",
    ),
    FakeRegistration(
        port=TestHarnessRunStoreInterface,
        build=InMemoryTestRunStore,
        note="the file store's rules over dicts",
    ),
    FakeRegistration(
        port=TestHarnessRunExecutorInterface,
        build=ScriptedTestRunExecutor,
        note="runs nothing, answers by argv",
    ),
    FakeRegistration(
        port=CoverageGatesInterface,
        build=ScriptedCoverageGates,
        note="gates pass unless scripted",
    ),
    FakeRegistration(
        port=CoverageDataKeeperInterface,
        build=InMemoryCoverageDataKeeper,
        note="remembers what was kept and restored",
    ),
    FakeRegistration(
        port=EnvironmentProbeInterface,
        build=ScriptedEnvironmentProbe,
        note="a fixed environment with real name patterns",
    ),
    FakeRegistration(
        port=HarnessInstanceInterface,
        build=ScriptedHarnessInstance,
        note="scripted answers, abandon and failure on cue",
    ),
    FakeRegistration(
        port=TestHarnessRequestBuilderInterface,
        build=FixedRequestBuilder,
        note="builds requests with a fixed environment and clock",
    ),
    FakeRegistration(
        port=ReuseFastPathInterface, build=ScriptedFastPath, note="scripted repeat answers"
    ),
    FakeRegistration(
        port=HarnessClientInterface,
        build=ScriptedHarnessClient,
        note="scripted answers, recorded calls, failure on cue",
    ),
    FakeRegistration(
        port=SupervisorSpawnerInterface,
        build=RecordingSupervisorSpawner,
        note="records each spawn and starts nothing",
    ),
    FakeRegistration(
        port=HarnessCompositionInterface,
        build=InMemoryHarnessComposition,
        note="the harness composition over the in-memory harness fakes",
    ),
)

DRIVER_SEAMS: tuple[type, ...] = (
    LoopServiceProcessInterface,
    ProbeCacheInterface,
    ProbeConsumerInterface,
    DeadLetterReplierInterface,
    ControlConsumerInterface,
    BoundedClaudeLoopInterface,
    LoopRouterInterface,
    MeasuredResidencyBoundsInterface,
    SeatBacklogInterface,
    ResidentSeatSchedulerInterface,
    ModelRuntimeInterface,
    OllamaJsonTransportInterface,
    WorktreeFenceInterface,
    SeatHostInterface,
    LocalRunInterface,
    LocalRunExecutorInterface,
    RouteStoreInterface,
    LoopCursorStoreInterface,
    RunResultStoreInterface,
    LoopMeasurementLogInterface,
    AppsApiInterface,
    FleetLedgerProjectInterface,
    AmqpClientInterface,
    ModelTurnRecorderInterface,
    ResourcesFactoryInterface,
    SurfaceRequeuerInterface,
    SurfaceTransportSelectorInterface,
    QueuedBlobInterface,
    QueuedCacheInterface,
    DirectSurfaceFactoryInterface,
    QueuedConfigStoreInterface,
    QueuedDocsInterface,
    QueuedEmailInterface,
    QueuedFilesInterface,
    QueuedMessagingInterface,
    QueuedSecretsInterface,
    QueuedSiemInterface,
    QueuedSmsInterface,
    QueuedTrackerInterface,
    SurfaceTextAnswerInterface,
    SurfaceCallerScopeInterface,
    SurfaceReplyRouterInterface,
    SurfaceLaneTopologyInterface,
    SurfaceLaneHostInterface,
    SurfaceFailurePolicyInterface,
    SurfaceExecutorInterface,
    CacheLaneHandlerInterface,
    LatencyRecorderInterface,
    SurfaceLaneMeterInterface,
    SurfaceRequestDispatcherInterface,
    SurfaceDeadLetterReconcilerInterface,
    SurfaceGuardedExecutorInterface,
    SurfaceLaneClientInterface,
    SurfaceLedgerRecorderInterface,
    AsyncEngineFactoryInterface,
    PostgresOrmInterface,
    PostgresSurfaceOperationRepositoryInterface,
    PostgresSurfaceDeadLetterRepositoryInterface,
    AddressResolverInterface,
    PinnedConnectionFactoryInterface,
    SocketConnectorInterface,
    StreamConnectorInterface,
    UrlOpenerInterface,
    OllamaTransportInterface,
    ExecutableLocatorInterface,
    SyncCommandRunnerInterface,
    InterpreterPrefixInterface,
    ProcessGroupKillerInterface,
    CommandExecutorInterface,
    AsyncioProcessSpawnerInterface,
    SpawnedProcessInterface,
    JobWakeupOpenerInterface,
    CloudClientSelectorInterface,
    PostgresLedgerRepositoryInterface,
    SysfsGpuProbeInterface,
    PostgresLocalServiceInterface,
    SigtermLatchInterface,
    RunnableAppInterface,
    TestHarnessTopologyInterface,
    AmqpClientInterface,
    MachineLockInterface,
    WorkingTreeDigestInterface,
    AtomicFileInterface,
    TestHarnessRunStoreInterface,
    TestHarnessRunExecutorInterface,
    MachineLoadReaderInterface,
    CoverageGatesInterface,
    CoverageDataKeeperInterface,
    EnvironmentProbeInterface,
    DatabaseVersionReaderInterface,
    HarnessInstanceInterface,
    TestHarnessRequestBuilderInterface,
    ReuseFastPathInterface,
    SupervisorSpawnerInterface,
    HarnessClientInterface,
    HarnessCompositionInterface,
)

EXEMPT: Mapping[str, ExemptReason] = {
    "explorer.SkipRegistryInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RecordingSovereignChatInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MeasurementFanOutInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MeasurementSamplingInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MeasurementTickerInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.AutonomousRunnerInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.DoctorCheckInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.EnqueueResultInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.ListSessionsInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.ResumeSessionInterface": ExemptReason.CLASS_CONTRACT,
    "claudeloop.RunPlanInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.AutonomousRunnerInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.DoctorInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.ListThreadsInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.PreflightInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.ResumeThreadInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.RunControlSupportInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.RunPlanSupportInterface": ExemptReason.CLASS_CONTRACT,
    "codexloop.RunnerSupportInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpAgentInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpBootstrapInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpGatePrompterInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpJournalingChannelInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpKeepAliveInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpLiveFeedInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpPromptTurnInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpSearxngStepInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpSessionJournalInterface": ExemptReason.CLASS_CONTRACT,
    "engine.AcpSessionServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BoundedPreflightInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildBriefInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignSkipServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildDecomposeHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildDependencyWaitInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildImplementHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildIntegrateHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildKickoffInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildVerifyHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BusDeadLetterGateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BusDeadLetterHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ConductorPreflightInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ConformanceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DefectGateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GatePreflightInterface": ExemptReason.CLASS_CONTRACT,
    "engine.UnstartableGateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VerifyStandingInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DefectTriageInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeferringHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeliveryExhaustedGateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DependencyWaitInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerRotateHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerRotationSweepInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployAcceptanceHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployCancelHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployDesignBridgeHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployDesignHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployExecuteHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployInterviewHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployPlanHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeploymentPlanEvaluatorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeploymentControlRequestsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeploymentPlanReportInterface": ExemptReason.VALUE_CONTRACT,
    "engine.DeployReviewDemoHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployReviewHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployReviewRoutingHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployReviewTriageHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeployRollbackHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeploySynthesizeHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignAcceptanceServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignAutoAcceptInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignInterviewHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignResearchHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignSpecHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignSpecSupportInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DesignSynthesizeHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DeterministicBriefProducerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DoctorChecksInterface": ExemptReason.CLASS_CONTRACT,
    "engine.DriverFailoverServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineDispatchServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineFailoverCoordinatorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineFailoverGuardInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineFailoverProberInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineFailoverServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineHealthServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineSelectionInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineSelectorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.FailoverHandoffGateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GateAnswerServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GateAutoAnswerSweepInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GateNoticeServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GateReminderInterface": ExemptReason.CLASS_CONTRACT,
    "engine.GateTimeoutSweepInterface": ExemptReason.CLASS_CONTRACT,
    "engine.HandoffOutcomeInterface": ExemptReason.CLASS_CONTRACT,
    "engine.HubInputsServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.HubServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.InformationProbeInterface": ExemptReason.CLASS_CONTRACT,
    "engine.InterviewSessionInterface": ExemptReason.CLASS_CONTRACT,
    "engine.JobDispatcherInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerBudgetSourceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerExporterInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerPublicationInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerSiteBuilderInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LedgerSnapshotInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LocalStackInstallerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LoopCapabilitiesServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LoopCatalogInterface": ExemptReason.CLASS_CONTRACT,
    "engine.LoopsBundleSettingsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaGenerateHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaPlanFanoutInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaPollHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaPreviewHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaPromptHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaProviderSelectorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaRegenerateHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaReviewDocumentsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaReviewHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MediaReviewStateInterface": ExemptReason.CLASS_CONTRACT,
    "engine.MultiProjectWorkerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.OperatorProjectionInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ProjectAbandonmentInterface": ExemptReason.CLASS_CONTRACT,
    "engine.BuildReplanInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ProjectConfigRefreshInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ProjectBudgetServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ProjectKickoffInterface": ExemptReason.CLASS_CONTRACT,
    "engine.QuestionBatchInterface": ExemptReason.CLASS_CONTRACT,
    "engine.QueuePriorityServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.QueueReapReportInterface": ExemptReason.CLASS_CONTRACT,
    "engine.QueueReaperInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RemoteCommandServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ResearchContextInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ResearchGapRecordsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ReviewCollectHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ReviewDemoHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ReviewDeploymentChoiceHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ReviewPublishHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.ReviewTriageHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RotationHandoffServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RotationRecordingHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RotationSeedServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RunInputsServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RunInputsSettingsLoaderInterface": ExemptReason.CLASS_CONTRACT,
    "engine.EngineRunMeterInterface": ExemptReason.PURE_POLICY,
    "engine.RunOutcomeInterface": ExemptReason.CLASS_CONTRACT,
    "engine.RunWebGrantsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SearchTokenizerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SeedPromptInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SelectingEngineProviderInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SelectingLoopProviderInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SessionRegistrySweepInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SessionTokenLookupInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SessionWebPrincipalsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.SpendMeteringLedgerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.StandardLibraryLoggerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.StateSyncServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.TextVerdictFallbackInterface": ExemptReason.CLASS_CONTRACT,
    "engine.UltraControlServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VerdictExtractionInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualAcceptanceServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualAssetEvidenceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualInventoryHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualPlanHandlerInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualRouteBackInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualSettingsInterface": ExemptReason.CLASS_CONTRACT,
    "engine.VisualSpecInterface": ExemptReason.CLASS_CONTRACT,
    "engine.WebConnectorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.WebToolsServiceInterface": ExemptReason.CLASS_CONTRACT,
    "engine.WindDownOrchestratorInterface": ExemptReason.CLASS_CONTRACT,
    "engine.JobScopeInterface": ExemptReason.PURE_POLICY,
    "engine.LoopSelectorInterface": ExemptReason.PURE_POLICY,
    "engine.WorkerLoopInterface": ExemptReason.CLASS_CONTRACT,
    "qwenloop.AutonomousRunnerInterface": ExemptReason.CLASS_CONTRACT,
    "qwenloop.BackendSelectorInterface": ExemptReason.CLASS_CONTRACT,
    "qwenloop.DefaultModelSelectorInterface": ExemptReason.CLASS_CONTRACT,
    "qwenloop.ModelBenchInterface": ExemptReason.CLASS_CONTRACT,
    "qwenloop.StormInterface": ExemptReason.CLASS_CONTRACT,
    "runners.CompletionInterface": ExemptReason.CLASS_CONTRACT,
    "skills.ContextEngineErrorInterface": ExemptReason.CLASS_CONTRACT,
}

PENDING: Mapping[str, str] = {
    "claudeloop.AgentGatewayInterface": "fakes-tenant-claude-1",
    "claudeloop.AuditLogInterface": "fakes-tenant-claude-1",
    "claudeloop.CapacityProbeInterface": "fakes-tenant-claude-1",
    "claudeloop.DoctorEnvironmentInterface": "fakes-tenant-claude-1",
    "claudeloop.NotifierInterface": "fakes-tenant-claude-1",
    "claudeloop.NullEventSinkInterface": "fakes-tenant-claude-1",
    "claudeloop.NullLoggerInterface": "fakes-tenant-claude-1",
    "claudeloop.NullNotifierInterface": "fakes-tenant-claude-1",
    "claudeloop.NullRunControlInterface": "fakes-tenant-claude-1",
    "claudeloop.NullRunResourcesInterface": "fakes-tenant-claude-1",
    "claudeloop.NullSavePointStoreInterface": "fakes-tenant-claude-1",
    "claudeloop.NullSessionLockInterface": "fakes-tenant-claude-1",
    "claudeloop.NullSnapshotSinkInterface": "fakes-tenant-claude-1",
    "claudeloop.NullStateBusInterface": "fakes-tenant-claude-1",
    "claudeloop.NullStateStoreInterface": "fakes-tenant-claude-1",
    "claudeloop.NullStreamUiInterface": "fakes-tenant-claude-1",
    "claudeloop.ProgressReporterInterface": "fakes-tenant-claude-1",
    "claudeloop.RunEventSinkInterface": "fakes-tenant-claude-1",
    "claudeloop.RunResourcesInterface": "fakes-tenant-claude-1",
    "claudeloop.RunSnapshotSinkInterface": "fakes-tenant-claude-1",
    "claudeloop.SavePointStoreInterface": "fakes-tenant-claude-1",
    "claudeloop.SessionCatalogInterface": "fakes-tenant-claude-1",
    "codexloop.AgentGatewayInterface": "fakes-tenant-codex",
    "codexloop.AuditLogInterface": "fakes-tenant-codex",
    "codexloop.CapacityProbeInterface": "fakes-tenant-codex",
    "codexloop.DoctorEnvironmentInterface": "fakes-tenant-codex",
    "codexloop.NotifierInterface": "fakes-tenant-codex",
    "codexloop.NullLoggerInterface": "fakes-tenant-codex",
    "codexloop.ProgressReporterInterface": "fakes-tenant-codex",
    "codexloop.RunEventSinkInterface": "fakes-tenant-codex",
    "codexloop.RunResourcesInterface": "fakes-tenant-codex",
    "codexloop.RunSnapshotSinkInterface": "fakes-tenant-codex",
    "codexloop.SavePointStoreInterface": "fakes-tenant-codex",
    "codexloop.StateBusInterface": "fakes-tenant-codex",
    "codexloop.ThreadCatalogInterface": "fakes-tenant-codex",
    "engine.AcpHubPortInterface": "fakes-root-stragglers",
    "engine.BootstrapLockInterface": "fakes-root-stragglers",
    "engine.BriefProducerInterface": "fakes-root-stragglers",
    "engine.BuildCheckpointInterface": "fakes-root-stragglers",
    "engine.CallerIdentityInterface": "fakes-root-stragglers",
    "engine.CheckoutLocatorInterface": "fakes-root-stragglers",
    "engine.CheckoutViewInterface": "fakes-root-stragglers",
    "engine.ClientChannelInterface": "fakes-root-stragglers",
    "engine.DependencyInstallerInterface": "fakes-root-stragglers",
    "engine.DesignAcceptorInterface": "fakes-root-stragglers",
    "engine.DoctorProbeInterface": "fakes-root-stragglers",
    "engine.DriverLedgerPortInterface": "fakes-root-stragglers",
    "engine.DriverWorkspacePortInterface": "fakes-root-stragglers",
    "engine.EngineProbeWorkspaceInterface": "fakes-root-stragglers",
    "engine.EnqueuerInterface": "fakes-root-stragglers",
    "engine.GateLookupInterface": "fakes-root-stragglers",
    "engine.HostConnectorInterface": "fakes-root-stragglers",
    "engine.HubDocumentsInterface": "fakes-root-stragglers",
    "engine.HubLocatorInterface": "fakes-root-stragglers",
    "engine.HubProbesInterface": "fakes-root-stragglers",
    "engine.InputStoreInterface": "fakes-root-stragglers",
    "engine.LedgerRangeReaderInterface": "fakes-root-stragglers",
    "engine.LoopCapabilitiesInterface": "fakes-root-stragglers",
    "engine.LoopMarketplacesInterface": "fakes-root-stragglers",
    "engine.LoopSnapshotRemoverInterface": "fakes-root-stragglers",
    "engine.MediaAssetStoreInterface": "fakes-root-stragglers",
    "engine.MediaCursorStoreInterface": "fakes-root-stragglers",
    "engine.MediaHandlerBaseInterface": "fakes-root-stragglers",
    "engine.MediaPromptStoreInterface": "fakes-root-stragglers",
    "engine.MediaProviderCatalogInterface": "fakes-root-stragglers",
    "engine.MediaProviderInterface": "fakes-root-stragglers",
    "engine.MediaReviewStoreInterface": "fakes-root-stragglers",
    "engine.MediaSpendRecorderInterface": "fakes-root-stragglers",
    "engine.OpenGateReaderInterface": "fakes-root-stragglers",
    "engine.PassInterface": "fakes-root-stragglers",
    "engine.PostgresInstallerInterface": "fakes-root-stragglers",
    "engine.PriorityGrantReaderInterface": "fakes-root-stragglers",
    "engine.ProcessPortInterface": "fakes-root-stragglers",
    "engine.ProjectLifecycleInterface": "fakes-root-stragglers",
    "engine.ProjectLookupInterface": "fakes-root-stragglers",
    "engine.ProjectReaderInterface": "fakes-root-stragglers",
    "engine.PublisherInterface": "fakes-root-stragglers",
    "engine.RemoteWorkflowForgeInterface": "fakes-root-stragglers",
    "engine.RepositoryTelemetryInterface": "fakes-root-stragglers",
    "engine.RetiredWorktreesInterface": "fakes-root-stragglers",
    "engine.RunFolderWriterInterface": "fakes-root-stragglers",
    "engine.RunInputLedgerInterface": "fakes-root-stragglers",
    "engine.SabbathGateInterface": "fakes-root-stragglers",
    "engine.SearxngProvisionerInterface": "fakes-root-stragglers",
    "engine.ServiceLoaderInterface": "fakes-root-stragglers",
    "engine.ServiceUnitsInterface": "fakes-root-stragglers",
    "engine.SessionPrincipalListingInterface": "fakes-root-stragglers",
    "engine.SessionPrincipalRegistryInterface": "fakes-root-stragglers",
    "engine.SessionTokenFilesInterface": "fakes-root-stragglers",
    "engine.SessionTokenSourceInterface": "fakes-root-stragglers",
    "engine.StateCipherInterface": "fakes-root-stragglers",
    "engine.StateRemoteInterface": "fakes-root-stragglers",
    "engine.StateStoreInterface": "fakes-root-stragglers",
    "engine.TrustedTableReaderInterface": "fakes-root-stragglers",
    "engine.VibeySkillsContextCompilerInterface": "fakes-root-stragglers",
    "engine.WebFetchPortInterface": "fakes-root-stragglers",
    "engine.WebSearchPortInterface": "fakes-root-stragglers",
    "qwenloop.ClockInterface": "fakes-tenant-qwen-1",
    "qwenloop.HostPlatformInterface": "fakes-tenant-qwen-1",
    "qwenloop.OllamaModelProbeInterface": "fakes-tenant-qwen-1",
    "qwenloop.OllamaProbeInterface": "fakes-tenant-qwen-1",
    "qwenloop.RunStoreInterface": "fakes-tenant-qwen-1",
    "qwenloop.ToolExecutorInterface": "fakes-tenant-qwen-1",
    "qwenloop.TurnDispatcherInterface": "fakes-tenant-qwen-1",
}
