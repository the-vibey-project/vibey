# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
import logging
import os
import platform
import sys
from collections.abc import AsyncIterator, Callable, Coroutine, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, Final, cast
from uuid import uuid4

import httpx
from platformdirs import user_cache_path, user_config_path, user_state_path

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.verify_independence_policy import VerifyIndependencePolicy
from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy
from vibey.application.engine.services.acp_agent import AcpAgent
from vibey.application.engine.services.acp_bootstrap import AcpBootstrap
from vibey.application.engine.services.acp_gate_prompter import AcpGatePrompter
from vibey.application.engine.services.acp_journaling_channel import AcpJournalingChannel
from vibey.application.engine.services.acp_keep_alive import AcpKeepAlive
from vibey.application.engine.services.acp_live_feed import AcpLiveFeed
from vibey.application.engine.services.acp_prompt_turn import AcpPromptTurn
from vibey.application.engine.services.acp_searxng_step import AcpSearxngStep
from vibey.application.engine.services.acp_session_journal import AcpSessionJournal
from vibey.application.engine.services.build_decompose_handler import BuildDecomposeHandler
from vibey.application.engine.services.build_implement_handler import BuildImplementHandler
from vibey.application.engine.services.build_integrate_handler import BuildIntegrateHandler
from vibey.application.engine.services.build_plan_review_handler import BuildPlanReviewHandler
from vibey.application.engine.services.build_replan import BuildReplan
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.bus_dead_letter_handler import BusDeadLetterHandler
from vibey.application.engine.services.conductor_preflight import ConductorPreflight
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.corpus_shadow_recorder import CorpusShadowRecorder
from vibey.application.engine.services.deferring_handler import DeferringHandler
from vibey.application.engine.services.dependency_wait import DependencyWait
from vibey.application.engine.services.deploy_acceptance_handler import DeployAcceptanceHandler
from vibey.application.engine.services.deploy_cancel_handler import DeployCancelHandler
from vibey.application.engine.services.deploy_design_bridge_handler import DeployDesignBridgeHandler
from vibey.application.engine.services.deploy_execute_handler import DeployExecuteHandler
from vibey.application.engine.services.deploy_interview_handler import DeployInterviewHandler
from vibey.application.engine.services.deploy_plan_handler import DeployPlanHandler
from vibey.application.engine.services.deploy_review_demo_handler import DeployReviewDemoHandler
from vibey.application.engine.services.deploy_review_routing_handler import (
    DeployReviewRoutingHandler,
)
from vibey.application.engine.services.deploy_review_triage_handler import DeployReviewTriageHandler
from vibey.application.engine.services.deploy_rollback_handler import DeployRollbackHandler
from vibey.application.engine.services.deploy_synthesize_handler import DeploySynthesizeHandler
from vibey.application.engine.services.deployment_plan_evaluator import (
    DeploymentPlanEvaluator,
)
from vibey.application.engine.services.design_interview_handler import DesignInterviewHandler
from vibey.application.engine.services.design_research_handler import DesignResearchHandler
from vibey.application.engine.services.design_skip_service import DesignSkipService
from vibey.application.engine.services.design_spec_handler import DesignSpecHandler
from vibey.application.engine.services.design_synthesize_handler import DesignSynthesizeHandler
from vibey.application.engine.services.doctor_checks import DoctorChecks
from vibey.application.engine.services.engine_dispatch_service import EngineDispatchService
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.evidence_weights_deriver import EvidenceWeightsDeriver
from vibey.application.engine.services.gate_answer_service import GateAnswerService
from vibey.application.engine.services.gate_notice_service import GateNoticeService
from vibey.application.engine.services.gate_preflight import GatePreflight
from vibey.application.engine.services.gate_reminder import GateReminder
from vibey.application.engine.services.gate_timeout_sweep import GateTimeoutSweep
from vibey.application.engine.services.information_probe import InformationProbe
from vibey.application.engine.services.interfaces.acp_agent_interface import AcpAgentInterface
from vibey.application.engine.services.interfaces.acp_bootstrap_interface import (
    AcpBootstrapInterface,
)
from vibey.application.engine.services.interfaces.acp_keep_alive_interface import (
    AcpKeepAliveInterface,
)
from vibey.application.engine.services.interfaces.acp_prompt_turn_interface import (
    AcpPromptTurnInterface,
)
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.bootstrap_lock_interface import (
    BootstrapLockInterface,
)
from vibey.application.engine.services.interfaces.bus_inspector_port_interface import (
    BusInspectorPortInterface,
)
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.client_channel_interface import (
    ClientChannelInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.design_provider_interface import (
    DesignProviderInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.doctor_probe_interface import DoctorProbeInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.eternity_gate_interface import (
    EternityGateInterface,
)
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.host_connector_interface import (
    HostConnectorInterface,
)
from vibey.application.engine.services.interfaces.input_store_interface import InputStoreInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.postgres_installer_interface import (
    PostgresInstallerInterface,
)
from vibey.application.engine.services.interfaces.queue_consumer_control_interface import (
    QueueConsumerControlInterface,
)
from vibey.application.engine.services.interfaces.run_inputs_service_interface import (
    RunInputsServiceInterface,
)
from vibey.application.engine.services.interfaces.sabbath_gate_interface import SabbathGateInterface
from vibey.application.engine.services.interfaces.searxng_provisioner_interface import (
    SearxngProvisionerInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.application.engine.services.interfaces.service_loader_interface import (
    ServiceLoaderInterface,
)
from vibey.application.engine.services.interfaces.service_units_interface import (
    ServiceUnitsInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
    VisualInventoryProducerInterface,
)
from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
    WorkPlanProducerInterface,
)
from vibey.application.engine.services.job_dispatcher import JobDispatcher
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.application.engine.services.ledger_rotate_handler import LedgerRotateHandler
from vibey.application.engine.services.ledger_rotation_sweep import LedgerRotationSweep
from vibey.application.engine.services.loop_capabilities_service import LoopCapabilitiesService
from vibey.application.engine.services.loop_selector import LoopSelector
from vibey.application.engine.services.loops_bundle_settings import LoopsBundleSettings
from vibey.application.engine.services.measurement_fan_out import MeasurementFanOut
from vibey.application.engine.services.media_generate_handler import MediaGenerateHandler
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_plan_fanout import MediaPlanFanout
from vibey.application.engine.services.media_poll_handler import MediaPollHandler
from vibey.application.engine.services.media_preview_handler import MediaPreviewHandler
from vibey.application.engine.services.media_prompt_handler import MediaPromptHandler
from vibey.application.engine.services.media_provider_selector import MediaProviderSelector
from vibey.application.engine.services.media_regenerate_handler import MediaRegenerateHandler
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.application.engine.services.media_review_state import MediaReviewState
from vibey.application.engine.services.project_abandonment import ProjectAbandonment
from vibey.application.engine.services.project_budget_service import ProjectBudgetService
from vibey.application.engine.services.project_config_refresh import ProjectConfigRefresh
from vibey.application.engine.services.queue_priority_service import QueuePriorityService
from vibey.application.engine.services.queue_reaper import QueueReaper
from vibey.application.engine.services.review_collect_handler import ReviewCollectHandler
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.application.engine.services.review_deployment_choice_handler import (
    ReviewDeploymentChoiceHandler,
)
from vibey.application.engine.services.review_publish_handler import ReviewPublishHandler
from vibey.application.engine.services.review_triage_handler import ReviewTriageHandler
from vibey.application.engine.services.rotation_handoff_service import RotationHandoffService
from vibey.application.engine.services.rotation_recording_handler import RotationRecordingHandler
from vibey.application.engine.services.rotation_seed_service import RotationSeedService
from vibey.application.engine.services.run_inputs_service import RunInputsService
from vibey.application.engine.services.run_inputs_settings_loader import RunInputsSettingsLoader
from vibey.application.engine.services.run_web_grants import RunWebGrants
from vibey.application.engine.services.selecting_engine_provider import SelectingEngineProvider
from vibey.application.engine.services.selecting_loop_provider import SelectingLoopProvider
from vibey.application.engine.services.session_registry_sweep import SessionRegistrySweep
from vibey.application.engine.services.session_web_principals import SessionWebPrincipals
from vibey.application.engine.services.spend_metering_ledger import SpendMeteringLedger
from vibey.application.engine.services.ultra_control_service import UltraControlService
from vibey.application.engine.services.visual_asset_evidence import VisualAssetEvidence
from vibey.application.engine.services.visual_inventory_handler import VisualInventoryHandler
from vibey.application.engine.services.visual_plan_handler import VisualPlanHandler
from vibey.application.engine.services.visual_route_back import VisualRouteBack
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.application.engine.services.web_connector import WebConnector
from vibey.application.engine.services.wind_down_orchestrator import WindDownOrchestrator
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.bootstrap.engine.models.acp_machine import AcpMachine
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.models.database_not_configured import DatabaseNotConfigured
from vibey.bootstrap.engine.services._closure_factory import _ClosureFactory
from vibey.bootstrap.engine.services.engine_failover_seams import EngineFailoverSeams
from vibey.bootstrap.engine.services.interfaces.bootstrap_support_interface import (
    BootstrapSupportInterface,
)
from vibey.bootstrap.engine.services.interfaces.resources_factory_interface import (
    ResourcesFactoryInterface,
)
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.postgres_resources_factory import PostgresResourcesFactory
from vibey.bootstrap.engine.services.rabbit_mq_queue_composition import RabbitMqQueueComposition
from vibey.bootstrap.engine.services.served_loops import ServedLoops
from vibey.bootstrap.engine.services.service_mode_composition import ServiceModeComposition
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.bootstrap.engine.services.worker_gate_seams import WorkerGateSeams
from vibey.bootstrap.skills.services.skill import Skill
from vibey.capabilities.runners.services.capability_resolver import CapabilityResolver
from vibey.capabilities.runners.services.interfaces.capability_resolver_interface import (
    CapabilityResolverInterface,
)
from vibey.capabilities.runners.services.interfaces.sidecar_lock_interface import (
    SidecarLockInterface,
)
from vibey.capabilities.runners.services.marketplace_manifest import MarketplaceManifest
from vibey.capabilities.runners.services.sidecar_lock import SidecarLock
from vibey.capabilities.runners.services.snapshot_document_store import SnapshotDocumentStore
from vibey.domain.engine.models.build_config import BuildConfig
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_mode import CorpusMode
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.design_research_config import (
    DesignResearchConfig,
)
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.evidence_config import EvidenceConfig
from vibey.domain.engine.models.otlp_config import OtlpConfig
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_defect_config import (
    QueueDefectConfig,
)
from vibey.domain.engine.models.run_inputs_settings import RunInputsSettings
from vibey.domain.engine.models.supervisor import Supervisor
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.models.telemetry_config import TelemetryConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.engine.services.acp_modes import AcpModes
from vibey.domain.engine.services.acp_session_replay import AcpSessionReplay
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.acp_update_mapper import AcpUpdateMapper
from vibey.domain.engine.services.auto_slicer import AutoSlicer
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.decomposition_planner import DecompositionPlanner
from vibey.domain.engine.services.gate_permission_mapper import GatePermissionMapper
from vibey.domain.engine.services.host_tools import HostTools
from vibey.domain.engine.services.hub_chat import HubChat
from vibey.domain.engine.services.input_store_location import InputStoreLocation
from vibey.domain.engine.services.interfaces.queue_reap_config_interface import (
    QueueReapConfigInterface,
)
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.domain.engine.services.notifications_config import NotificationsConfig
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.supervisor_planner import SupervisorPlanner
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.controllers.hub_start_router import HubStartRouter
from vibey.infrastructure.engine.controllers.running_hub import RunningHub
from vibey.infrastructure.engine.controllers.secrets_session_token_source import (
    SecretsSessionTokenSource,
)
from vibey.infrastructure.engine.controllers.session_registry import SessionRegistry
from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport
from vibey.infrastructure.engine.models.engine_invocation_not_configured import (
    EngineInvocationNotConfigured,
)
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.guarded_ledger_writer import GuardedLedgerWriter
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.otlp_unavailable_error import OtlpUnavailableError
from vibey.infrastructure.engine.models.supervisor_support import SupervisorSupport
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)
from vibey.infrastructure.engine.repositories.file_design_spec_repository import (
    FileDesignSpecRepository,
)
from vibey.infrastructure.engine.repositories.file_media_asset_store import FileMediaAssetStore
from vibey.infrastructure.engine.repositories.file_media_cursor_store import FileMediaCursorStore
from vibey.infrastructure.engine.repositories.file_media_prompt_store import FileMediaPromptStore
from vibey.infrastructure.engine.repositories.file_media_review_store import FileMediaReviewStore
from vibey.infrastructure.engine.repositories.file_visual_inventory_repository import (
    FileVisualInventoryRepository,
)
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.hash_addressed_input_store import (
    HashAddressedInputStore,
)
from vibey.infrastructure.engine.repositories.job_queue_sampler import JobQueueSampler
from vibey.infrastructure.engine.repositories.lazy_input_store import LazyInputStore
from vibey.infrastructure.engine.repositories.marketplace_store import MarketplaceStore
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.postgres_ledger_rotation_record import (
    PostgresLedgerRotationRecord,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.repositories.postgres_run_input_ledger import (
    PostgresRunInputLedger,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_queue_sampler import RabbitMqQueueSampler
from vibey.infrastructure.engine.repositories.seaweed_fs_input_store import SeaweedFsInputStore
from vibey.infrastructure.engine.repositories.session_token_store import SessionTokenStore
from vibey.infrastructure.engine.services.acp_command_runner import AcpCommandRunner
from vibey.infrastructure.engine.services.acp_hub_client import AcpHubClient
from vibey.infrastructure.engine.services.acp_postgres_installer import AcpPostgresInstaller
from vibey.infrastructure.engine.services.acp_service_units import AcpServiceUnits
from vibey.infrastructure.engine.services.agent_surface_provisioner import AgentSurfaceProvisioner
from vibey.infrastructure.engine.services.bootstrap_lock import BootstrapLock
from vibey.infrastructure.engine.services.bounded_hub_starter import BoundedHubStarter
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.configured_media_catalog import ConfiguredMediaCatalog
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.container_runtime import ContainerRuntime
from vibey.infrastructure.engine.services.corpus_location import CorpusLocation
from vibey.infrastructure.engine.services.correlation_log_context import CorrelationLogContext
from vibey.infrastructure.engine.services.declared_checkout_services import (
    DeclaredCheckoutServices,
)
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.eternity_ledger_recorder import (
    EternityLedgerRecorder,
)
from vibey.infrastructure.engine.services.family_telemetry_measurement_sink import (
    FamilyTelemetryMeasurementSink,
)
from vibey.infrastructure.engine.services.file_review_artifact_writer import (
    FileReviewArtifactWriter,
)
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout
from vibey.infrastructure.engine.services.folder_case import FolderCase
from vibey.infrastructure.engine.services.git_checkout_setup import GitCheckoutSetup
from vibey.infrastructure.engine.services.git_checkpoint import GitCheckpoint
from vibey.infrastructure.engine.services.git_hub_publisher import GitHubPublisher
from vibey.infrastructure.engine.services.git_marketplace_fetcher import GitMarketplaceFetcher
from vibey.infrastructure.engine.services.git_worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.services.harness_routing_environment import (
    HarnessRoutingEnvironment,
)
from vibey.infrastructure.engine.services.host_connector import HostConnector
from vibey.infrastructure.engine.services.host_installer import HostInstaller
from vibey.infrastructure.engine.services.host_wake_lock import HostWakeLock
from vibey.infrastructure.engine.services.hub_gateway import HubGateway
from vibey.infrastructure.engine.services.in_memory_azure_client_adapter import (
    InMemoryAzureClientAdapter,
)
from vibey.infrastructure.engine.services.integration_branch import IntegrationBranch
from vibey.infrastructure.engine.services.interfaces.hub_gateway_interface import (
    HubGatewayInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.marketplace_store_interface import (
    MarketplaceStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.searxng_serve_interface import (
    SearxngServeInterface,
)
from vibey.infrastructure.engine.services.interfaces.span_factory_interface import (
    SpanFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.startup_config_resolver_interface import (
    StartupConfigResolverInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.ledger_measurement_sink import LedgerMeasurementSink
from vibey.infrastructure.engine.services.ledger_media_spend_recorder import (
    LedgerMediaSpendRecorder,
)
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer
from vibey.infrastructure.engine.services.local_endpoint_environment import LocalEndpointEnvironment
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.local_marketplace_copier import LocalMarketplaceCopier
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.measure_config_loader import MeasureConfigLoader
from vibey.infrastructure.engine.services.no_follow_files import NoFollowFiles
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.otlp_exporter_factory import OtlpExporterFactory
from vibey.infrastructure.engine.services.postgres_queue_consumer_control import (
    PostgresQueueConsumerControl,
)
from vibey.infrastructure.engine.services.process_caller import ProcessCaller
from vibey.infrastructure.engine.services.project_checkout_locator import ProjectCheckoutLocator
from vibey.infrastructure.engine.services.project_priority_grant_reader import (
    ProjectPriorityGrantReader,
)
from vibey.infrastructure.engine.services.queue_backend_resolver import QueueBackendResolver
from vibey.infrastructure.engine.services.s3_request_signer import S3RequestSigner
from vibey.infrastructure.engine.services.searxng_files import SearxngFiles
from vibey.infrastructure.engine.services.searxng_provisioner import SearxngProvisioner
from vibey.infrastructure.engine.services.searxng_serve import SearxngServe
from vibey.infrastructure.engine.services.service_loader import ServiceLoader
from vibey.infrastructure.engine.services.service_manager_runner import ServiceManagerRunner
from vibey.infrastructure.engine.services.snapshot_pruner import SnapshotPruner
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.subprocess_automated_review_runner import (
    SubprocessAutomatedReviewRunner,
)
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner
from vibey.infrastructure.engine.services.supervisor_host import SupervisorHost
from vibey.infrastructure.engine.services.supervisor_installer import SupervisorInstaller
from vibey.infrastructure.engine.services.supervisor_settings_loader import SupervisorSettingsLoader
from vibey.infrastructure.engine.services.surface_meter import SurfaceMeter
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.timer_unit_renderer import TimerUnitRenderer
from vibey.infrastructure.engine.services.toml_trusted_table_reader import TomlTrustedTableReader
from vibey.infrastructure.engine.services.toml_trusted_table_writer import TomlTrustedTableWriter
from vibey.infrastructure.engine.services.urllib_media_transport import UrllibMediaTransport
from vibey.infrastructure.engine.services.user_config_folder import UserConfigFolder
from vibey.infrastructure.engine.services.user_state_folder import UserStateFolder
from vibey.infrastructure.engine.services.vibey_gh_feasibility_adapter import (
    VibeyGhFeasibilityAdapter,
)
from vibey.infrastructure.engine.services.vibey_skills_context_compiler import (
    VibeySkillsContextCompiler,
)
from vibey.infrastructure.gh.services.installed_distributions import InstalledDistributions
from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
    InstalledDistributionsInterface,
)
from vibey.infrastructure.runners.services.vibey_command import VibeyCommand


class BootstrapSupport(BootstrapSupportInterface):
    """Composition root: the only module that wires concrete adapters to ports."""

    _LOG = logging.getLogger(__name__)

    @classmethod
    @functools.cache
    def worker_gate_seams(cls) -> WorkerGateSeams:
        return WorkerGateSeams()

    """What every worker builder composes its gate seams through. Stateless."""

    @classmethod
    @functools.cache
    def engine_failover_seams(cls) -> EngineFailoverSeams:
        return EngineFailoverSeams()

    """What every full worker composes its engine failover through. Stateless."""

    @staticmethod
    def _design_research(resources: object) -> DesignResearchConfig:
        """The resolved `[design.research]` policy; a harness without one gets the default."""
        policy: DesignResearchConfig = getattr(resources, "design_research", DesignResearchConfig())
        return policy

    @staticmethod
    def _corpus_shadow(resources: object, clock: ClockInterface) -> CorpusShadowRecorder | None:
        """DESIGN research's shadow read of the local corpus, when `[design.corpus]` asks."""
        config: CorpusConfig = getattr(resources, "design_corpus", CorpusConfig())
        if config.mode is CorpusMode.OFF:
            return None
        measurements: MeasurementPortInterface | None = getattr(resources, "measurements", None)
        return CorpusShadowRecorder(
            ledger=cast("AppResources", resources).design_ledger,
            source=CorpusLocation().index(config.index),
            clock=clock,
            config=config,
            meter=None if measurements is None else CorpusMeter(measurements, clock),
        )

    @staticmethod
    def build_design_worker(
        *,
        resources: AppResources,
        project: ProjectRecord,
        provider: DesignProviderInterface,
        owner: str,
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
                    on_unavailable=BootstrapSupport._design_research(resources).on_unavailable,
                    corpus_shadow=BootstrapSupport._corpus_shadow(resources, clock),
                ),
                "design.synthesize": DesignSynthesizeHandler(
                    ledger=resources.design_ledger,
                    synthesizer=provider,
                    specs=resources.design_specs,
                ),
                "design.spec": DesignSpecHandler(specs=resources.design_specs),
            }
        )
        gate_notices, defects = BootstrapSupport.worker_gate_seams().compose(
            resources, StructlogAppLogger(owner=owner)
        )
        return WorkerLoop(
            wake_lock=HostWakeLock(),
            log_scope=CorrelationLogContext(),
            jobs=resources.jobs,
            gates=resources.gates,
            handler=dispatcher,
            owner=owner,
            logger=StructlogAppLogger(owner=owner),
            notifications=getattr(resources, "notifications", None),
            notification_config=project.config,
            tracer=getattr(resources, "telemetry_tracer", None),
            metrics=getattr(resources, "telemetry_metrics", None),
            telemetry_enabled=BootstrapSupport._telemetry_enabled(project.config),
            gate_notices=gate_notices,
            defects=defects,
        )

    @staticmethod
    def _media_seams(
        resources: AppResources,
    ) -> tuple[MediaPlanFanout, Mapping[str, JobHandlerInterface]]:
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
            MediaHandler.PROMPT_KIND: prompt,
            MediaHandler.GENERATE_KIND: generate,
            MediaHandler.POLL_KIND: poll,
            MediaHandler.PREVIEW_KIND: preview,
            MediaHandler.REVIEW_KIND: review,
            MediaHandler.REGENERATE_KIND: regenerate,
        }

    @staticmethod
    def visual_asset_evidence(resources: AppResources) -> VisualAssetEvidence:
        """The visual-ready guard's asset evidence: the same stores the review jobs write."""
        return VisualAssetEvidence(
            state=MediaReviewState(
                assets=FileMediaAssetStore(resources.projects),
                reviews=FileMediaReviewStore(resources.projects),
            )
        )

    @staticmethod
    def build_visual_worker(
        *,
        resources: AppResources,
        provider: VisualInventoryProducerInterface,
        owner: str,
        project: ProjectRecord | None = None,
    ) -> WorkerLoop:
        media_fanout, media_handlers = BootstrapSupport._media_seams(resources)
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
        gate_notices, defects = BootstrapSupport.worker_gate_seams().compose(
            resources, StructlogAppLogger(owner=owner)
        )
        return WorkerLoop(
            wake_lock=HostWakeLock(),
            log_scope=CorrelationLogContext(),
            jobs=resources.jobs,
            gates=resources.gates,
            handler=dispatcher,
            owner=owner,
            logger=StructlogAppLogger(owner=owner),
            notifications=getattr(resources, "notifications", None),
            notification_config=project.config if project is not None else None,
            tracer=getattr(resources, "telemetry_tracer", None),
            metrics=getattr(resources, "telemetry_metrics", None),
            telemetry_enabled=BootstrapSupport._telemetry_enabled(
                project.config if project is not None else {}
            ),
            gate_notices=gate_notices,
            defects=defects,
        )

    _KIND_LEASES: Mapping[str, timedelta] = {
        # Engine-driven jobs run for hours, renewing their lease as they go, so the lease
        # only has to outlast a missed heartbeat or two; control-plane jobs take minutes.
        # Everything unlisted gets a 2-minute lease (still >> the heartbeat
        # interval of lease/3, so a healthy worker never loses one).
        "build.implement": timedelta(minutes=30),
        "build.verify": timedelta(minutes=30),
        "build.decompose": timedelta(minutes=15),
        "build.plan": timedelta(minutes=15),
        "build.plan_review": timedelta(minutes=15),
        "build.integrate": timedelta(minutes=15),
        # A push and a pull request are a handful of network calls, each bounded at three minutes.
        "review.publish": timedelta(minutes=15),
        # One window: read, compress, store, read back.
        "ledger.rotate": timedelta(minutes=15),
    }

    @staticmethod
    def lease_for_kind(kind: str) -> timedelta:
        return BootstrapSupport._KIND_LEASES.get(kind, timedelta(minutes=2))

    @staticmethod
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

    @staticmethod
    def _standby_engines(
        project: ProjectRecord,
        local: LocalEngineSettings,
        allow_list: frozenset[EngineId] | None,
        environ: Mapping[str, str] = os.environ,
    ) -> frozenset[EngineId]:
        """The local engines switched on but not chosen (ADR-0143): in neither `--engines`
        nor `[engines].enabled`. Declaring `hybrid` dispatch (ADR-0079) chooses them all,
        since it declares local slots. `auto`, the default, chooses nothing."""
        dispatch = ConfigLoader.engine_dispatch_config().load(project.config, environ)
        if dispatch.mode == DispatchMode.HYBRID:
            return frozenset()
        descriptors = ClaudeloopLocalDescriptors.by_engine_id()
        return frozenset(
            engine
            for engine in local.enabled_engines
            if descriptors[engine].tier is EngineTier.LOCAL
            and engine not in (allow_list or frozenset())
            and not local.named(engine)
        )

    @staticmethod
    def _engine_dispatch(
        resources: AppResources,
        project: ProjectRecord,
        local_engines: tuple[EngineId, ...],
        adapters: Mapping[EngineId, EngineAdapterInterface],
        allow_list: frozenset[EngineId] | None,
        environ: Mapping[str, str] = os.environ,
    ) -> EngineDispatchService | None:
        """The project's hybrid engine dispatch (ADR-0079), or None for today's selection.

        None when the resources carry no dispatch store -- a resources object the faked harness
        built without a database. The local engines are the ones this worker can dispatch to:
        switched on, configured, and inside the `--engines` allow-list, exactly the pool the
        provider computes. claudeloop-local is paid-side (ADR-0137), so it holds no local slot
        and is not measured as one. Module-level, as `_engine_run_deadline` is, for the reason given
        there (ADR-0016's last resort, stated).
        """
        store = getattr(resources, "engine_dispatch_store", None)
        if store is None:
            return None
        pool = frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list
        return EngineDispatchService(
            store=store,
            config=ConfigLoader.engine_dispatch_config().load(project.config, environ),
            local_engines=tuple(
                engine
                for engine in local_engines
                if engine in pool
                and ClaudeloopLocalDescriptors.by_engine_id()[engine].tier is EngineTier.LOCAL
            ),
            clock=resources.clock,
            implementation=f"vibey-engine {VibeyVersion.CURRENT}",
            logger=StructlogAppLogger(owner="engine-dispatch"),
        )

    @staticmethod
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
        candidates: list[object] = [environ.get(BootstrapSupport.ENGINE_RUN_MINUTES_ENV)]
        engines = config.get("engines")
        if isinstance(engines, Mapping):
            candidates.append(engines.get("max_run_minutes"))
        for raw in candidates:
            if isinstance(raw, bool):
                continue
            if isinstance(raw, str):
                raw = int(raw.strip()) if raw.strip().isdigit() else None
            if isinstance(raw, int) and raw > 0:
                return timedelta(minutes=min(raw, BootstrapSupport.ENGINE_RUN_MINUTES_CEILING))
        return timedelta(minutes=BootstrapSupport.DEFAULT_ENGINE_RUN_MINUTES)

    @staticmethod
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
        return max(
            BootstrapSupport._engine_run_deadline(config, environ) for config in (*configs, {})
        )

    @staticmethod
    def compose_measurements(
        ledger_sink: MeasurementPortInterface, settings: MeasureConfig
    ) -> MeasurementPortInterface:
        """The ledger sink, with the family's telemetry after it unless `[measure]` says not.

        The ledger sink is first: a measurement never reaches telemetry without it.
        """
        if not settings.family_telemetry:
            return ledger_sink
        spans: SpanFactoryInterface | None = None
        if settings.family_spans:
            # Imported only when spans are asked for: the module warns at import without
            # the vibey[azure] extra.
            from vibey.infrastructure.bootstrap.services.telemetry_manager import (
                TelemetryManager,
            )

            spans = TelemetryManager.telemetry_manager_instance()
        return MeasurementFanOut((ledger_sink, FamilyTelemetryMeasurementSink(spans=spans)))

    @staticmethod
    def _independence_policy(
        config: Mapping[str, object], pool: frozenset[EngineId], clock: ClockInterface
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
        if BootstrapSupport._independent_review_required(config):
            return None
        return VerifyIndependencePolicy(pool=pool, clock=clock)

    @staticmethod
    def qwenloop_enabled(config: Mapping[str, object]) -> bool:
        """Return the resolved qwenloop feature switch for a project.

        The worker and CLI share ``LocalEngineSettings`` for all local engines; this
        compatibility helper keeps the long-standing bootstrap import while delegating
        precedence to that single resolver.
        """
        return LocalEngineSettings(environ=os.environ, config=config).enabled(EngineId.QWENLOOP)

    @staticmethod
    def _trusted_otlp_config(declared: TelemetryConfig) -> OtlpConfig:
        """`[telemetry.otlp]` from the person's own `vibey.toml`, never from a project's.

        Where telemetry goes, and which environment variable's value goes with it, decide where a
        credential is sent, so a checkout (whose `vibey.toml` anyone may have written) is not heard
        on it: the same trust rule as `[web]` and `[hub]` (ADR-0101). A project's file may only turn
        telemetry off, with `[telemetry] enabled = false`, which `build_app` still honours."""
        reader = TomlTrustedTableReader()
        person = BootstrapSupport.acp_user_config()
        if declared.otlp != OtlpConfig() and not reader.same_file(Path("vibey.toml"), person):
            BootstrapSupport._LOG.warning(
                "ignoring [telemetry.otlp] in this project's vibey.toml: OTLP export is set in "
                "your own %s",
                person,
            )
        try:
            table = reader.read_table(person, "telemetry")
            return Config.parse_otlp_config(dict(table)) if table else OtlpConfig()
        except ConfigError as exc:
            BootstrapSupport._LOG.warning("OTLP telemetry export is off: %s", exc)
            return OtlpConfig()

    @staticmethod
    def _build_telemetry_exporter(config: TelemetryConfig) -> TelemetryExporterInterface | None:
        """The OTLP exporter the person's `[telemetry.otlp]` declares, or None.

        Fail-open by design: telemetry is a side channel, so an exporter that cannot be built
        (the `vibey-engine[otlp]` extra is missing, a header is malformed) is logged and the
        worker runs on with the in-process record alone."""
        if not config.enabled:
            return None
        otlp = BootstrapSupport._trusted_otlp_config(config)
        if not otlp.enabled:
            return None
        try:
            return OtlpExporterFactory().create(otlp, os.environ)
        except OtlpUnavailableError as exc:
            BootstrapSupport._LOG.warning("OTLP telemetry export is off: %s", exc)
            return None

    @staticmethod
    def _telemetry_enabled(config: Mapping[str, object]) -> bool:
        """Resolve the project-level telemetry switch without importing infra config."""
        raw = config.get("telemetry")
        return not isinstance(raw, Mapping) or raw.get("enabled", True) is True

    @classmethod
    def _worker_engine_adapters(
        cls,
        resources: AppResources,
        project: ProjectRecord,
        engine_adapters: Mapping[EngineId, EngineAdapterInterface] | None,
        *,
        service: ServiceModeComposition | None = None,
    ) -> tuple[LocalEngineSettings, dict[EngineId, EngineAdapterInterface], ContainerIsolation]:
        """The engines a full worker runs, each as its sessions will be started."""
        adapters = dict(
            engine_adapters if engine_adapters is not None else resources.engine_adapters
        )
        # The one resolver for "which local engines are on" (ADR-0038): the `worker`
        # command asks the same one, so the pool it preflights is the pool this runs.
        # An injected adapter wins (the faked harness passes ScriptedEngines here).
        local = LocalEngineSettings(
            environ=os.environ,
            config=project.config,
            routing_overlay=getattr(resources, "harness_routing", {}),
        )
        for engine_id, local_adapter in local.adapters(
            LocalEndpointEnvironment(os.environ)
        ).items():
            adapters.setdefault(engine_id, local_adapter)
        # `[engines] invocation = "service"`: the same pool, reached through the two loops.
        if service is not None:
            adapters = dict(service.adapters(frozenset(adapters), project.config))
        # What each engine session may see of this worker's environment: an allow-list,
        # widened only by the project's `engine_environment` object and never onto vibey's
        # own DSN. Built here, from the project record, so a malformed or forbidden
        # declaration stops the worker before any session starts (12.h).
        engine_environment = EngineEnvironmentPolicy.from_config(project.config)
        adapters = {
            engine_id: engine_environment.applied_to(adapter)
            for engine_id, adapter in adapters.items()
        }
        # `container` isolation runs each loop session in a container behind the egress gate
        # (SECURITY.md 1, ADR-0008); `worktree`, the default, changes nothing. Read from the same
        # record, so a project that asks for isolation it cannot get stops the worker here.
        container_isolation = ContainerIsolation.from_config(project.config)
        adapters = {
            engine_id: container_isolation.applied_to(adapter)
            for engine_id, adapter in adapters.items()
        }
        return local, adapters, container_isolation

    @staticmethod
    def service_mode(resources: AppResources, *, owner: str) -> ServiceModeComposition | None:
        """The service-mode composition, or None when engines are local processes. Service
        mode with no broker URL raises before any adapter is built."""
        # Read as the other optional fields are: a stand-in for `resources` may carry none.
        settings = getattr(resources, "engine_invocation", None)
        if settings is None or settings.mode != "service":
            return None
        if resources.loop_client is None:
            raise EngineInvocationNotConfigured()
        probe_cwd = UserStateFolder().path() / "loop-probe"
        probe_cwd.mkdir(parents=True, exist_ok=True)
        return ServiceModeComposition(
            client=resources.loop_client,
            config=settings.loop_services,
            clock=resources.clock,
            caller=owner,
            probe_cwd=probe_cwd,
            # The plan of a session holding a web grant names this `vibey`, as in-process.
            vibey=str(VibeyCommand.vibey_command().resolve()),
        )

    @staticmethod
    def worker_engine_adapters(
        resources: AppResources,
        adapters: dict[EngineId, EngineAdapterInterface],
        *,
        owner: str,
        project_config: Mapping[str, object] | None = None,
    ) -> dict[EngineId, EngineAdapterInterface]:
        """The adapters this worker's engines are reached through: the given local processes,
        or in service mode one bus adapter per engine of the same pool."""
        service = BootstrapSupport.service_mode(resources, owner=owner)
        return (
            adapters
            if service is None
            else dict(service.adapters(frozenset(adapters), project_config))
        )

    @staticmethod
    def build_full_worker(
        *,
        resources: AppResources,
        project: ProjectRecord,
        design_provider: DesignProviderInterface,
        visual_provider: VisualInventoryProducerInterface,
        decomposer: WorkPlanProducerInterface,
        owner: str,
        engine_adapters: Mapping[EngineId, EngineAdapterInterface] | None = None,
        allow_list: frozenset[EngineId] | None = None,
        azure_client: CloudClientPortInterface | None = None,
        sabbath: SabbathGateInterface | None = None,
        deploy: DeployConfig | None = None,
        eternity: EternityGateInterface | None = None,
        gate_lock: asyncio.Lock | None = None,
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
        service = BootstrapSupport.service_mode(resources, owner=owner)
        local, adapters, container_isolation = BootstrapSupport._worker_engine_adapters(
            resources, project, engine_adapters, service=service
        )
        azure = azure_client if azure_client is not None else InMemoryAzureClientAdapter()
        deploy_config = deploy if deploy is not None else DeployConfig.from_mapping(project.config)
        clock = resources.clock
        notifications = getattr(resources, "notifications", None)
        telemetry_enabled = BootstrapSupport._telemetry_enabled(project.config)
        tracer = getattr(resources, "telemetry_tracer", None) if telemetry_enabled else None
        metrics = getattr(resources, "telemetry_metrics", None) if telemetry_enabled else None
        repo_root = Path(project.repo_path)
        deploy_state = FileDeploymentStateRepository(repo_root)
        deploy_design_ledger = PostgresReviewLedger(resources.ledger, phase=Phase.DEPLOY_DESIGN)
        deploy_execute_ledger = PostgresReviewLedger(resources.ledger, phase=Phase.DEPLOY_EXECUTE)
        # Composed once: the gate notices a handback gate is announced through are the worker's
        # own, so the failover and the loop share one service and one record of what was sent.
        gate_notices, defects = BootstrapSupport.worker_gate_seams().compose(
            resources, StructlogAppLogger(owner=owner)
        )
        # Engine failover (ADR-0070). The pool is what the provider will compute from the same two
        # inputs: failover is decided against the engines this worker can actually run.
        failover = BootstrapSupport.engine_failover_seams().compose(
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
        dispatch = BootstrapSupport._engine_dispatch(
            resources, project, local.enabled_engines, adapters, allow_list
        )
        standby = BootstrapSupport._standby_engines(project, local, allow_list)
        engine_provider: SelectingEngineProvider | SelectingLoopProvider
        if service is None:
            engine_provider = SelectingEngineProvider(
                selector=resources.engine_selector,
                health=resources.engine_health_service,
                adapters=adapters,
                jobs=resources.jobs,
                ledger=PostgresReviewLedger(resources.ledger, phase=Phase.BUILD),
                clock=clock,
                owner=owner,
                allow_list=allow_list,
                local_engines=local.enabled_engines,
                metrics=metrics,
                decisions=PostgresReviewLedger(resources.ledger, phase=Phase.BUILD),
                loop_selector=LoopSelector(descriptors=ClaudeloopLocalDescriptors.by_engine_id()),
                dispatch=dispatch,
                failover=failover.guard,
                failover_prober=failover.prober,
                standby=standby,
            )
        else:
            engine_provider = service.provider(
                resources,
                adapters=adapters,
                owner=owner,
                allow_list=allow_list,
                project_config=project.config,
                local_engines=local.enabled_engines,
                metrics=metrics,
                dispatch=dispatch,
                failover=failover.guard,
                failover_prober=failover.prober,
                standby=standby,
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
        rotation_seed = RotationSeedService(
            ledger=resources.ledger, write_ledger=GuardedLedgerWriter()
        )
        skills_context = VibeySkillsContextCompiler.compiler_from_config(
            project.config, repo_path=repo_root
        )
        # The person's pastes and files, given to every BUILD run the same way (SP-LOOPS Phase 3).
        # The `[inputs]` limits are read from the person's own `vibey.toml` at each run that has
        # inputs to give (fix round 1, R-B), never from the project's.
        run_inputs = BootstrapSupport.run_inputs_service(
            resources, BootstrapSupport.run_inputs_limits
        )
        # One runner for every gate command -- build.verify's gates and diff,
        # build.integrate's gates, REVIEW's automated checks -- built from the
        # project's `gates` config (per-command timeout, kill grace, Python-env
        # isolation; ADR-0018). Unset keys keep the defaults.
        # At `container` isolation the gate commands run in the same box as the sessions that wrote
        # the code they check (SECURITY.md 1), not as the worker's user.
        gate_runner = container_isolation.applied_to_gates(
            SubprocessGateRunner.from_config(
                project.config, log_dir=BootstrapSupport.gate_log_dir()
            )
        )
        run_deadline = BootstrapSupport._engine_run_deadline(project.config)
        # `[gates] test_command`, `working_directory` and `services`: where BUILD's gates run
        # and what the planner and the building session are told about them.
        declared_runner = DeclaredRunner.from_config(project.config)
        checkout_setup = GitCheckoutSetup(gate_runner)
        # `[gates] services_up` and friends: each checkout's own database or container.
        checkout_services = DeclaredCheckoutServices(gate_runner, declared_runner)
        # The person's locked capability snapshot, given to each BUILD run whose loop takes one
        # (SP-LOOPS Phase 4): `[loops]` and the lock are read at each run, never at the worker's start.
        loop_capabilities = BootstrapSupport.loop_capabilities_service(run_deadline)
        # Each BUILD run's own web-only grant from the hub running on this computer, if one is
        # (SP-LOOPS Phase 6, Task 5): looked for at each run, never at the worker's start.
        web_grants = BootstrapSupport.run_web_grants(run_deadline)

        def _recording(
            handler: JobHandlerInterface,
            adapter: EngineAdapterInterface,
            meter: SpendMeteringLedger,
        ) -> JobHandlerInterface:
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

        async def _implement(job: JobRecord) -> JobHandlerInterface:
            # Before an engine is chosen: an item that only waits for what it builds on is not an
            # engine selection, and counting each poll as one skewed the rotation's bookkeeping.
            if (deferral := await dependency_wait.deferral(job)) is not None:
                return DeferringHandler(deferral)
            adapter = await engine_provider.select_for(job)
            meter = SpendMeteringLedger(resources.build_ledger, metrics=metrics)
            handler = BuildImplementHandler(
                declared=declared_runner,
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
                measurements=resources.measurements,
                ultra_ledger=resources.ledger,
                checkpoint=GitCheckpoint(),
                specs=resources.design_specs,
                inputs=run_inputs,
                capabilities=loop_capabilities,
                web=web_grants,
                rotation_seed=rotation_seed,
                isolation=container_isolation.level,
                preflight=GatePreflight(
                    programs=gate_runner, jobs=resources.jobs, checkout=repo_root
                ),
            )
            return _recording(handler, adapter, meter)

        async def _verify(job: JobRecord) -> JobHandlerInterface:
            adapter = await engine_provider.select_for(job)
            meter = SpendMeteringLedger(resources.build_ledger, metrics=metrics)
            handler = BuildVerifyHandler(
                specs=resources.design_specs,
                services=checkout_services,
                declared=declared_runner,
                setup=checkout_setup,
                checkpoint=GitCheckpoint(),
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
                independence=BootstrapSupport._independence_policy(
                    project.config, engine_provider.pool, clock
                ),
                run_deadline=run_deadline,
                tracer=tracer,
                measurements=resources.measurements,
                isolation=container_isolation.level,
            )
            return _recording(handler, adapter, meter)

        async def _integrate(job: JobRecord) -> JobHandlerInterface:
            return BuildIntegrateHandler(
                services=checkout_services,
                declared=declared_runner,
                setup=checkout_setup,
                integration=IntegrationBranch(
                    repo_root,
                    naming=WorktreeNaming(job.project_id, job.cycle),
                    generated=declared_runner.generated,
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
                rerun_failed=BuildConfig.from_data(project.config).rerun_failed_gates,
            )

        media_fanout, media_handlers = BootstrapSupport._media_seams(resources)
        handlers: dict[str, JobHandlerInterface] = {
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
                on_unavailable=BootstrapSupport._design_research(resources).on_unavailable,
                corpus_shadow=BootstrapSupport._corpus_shadow(resources, clock),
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
            "build.plan_review": BuildPlanReviewHandler(
                jobs=resources.jobs,
                gates=resources.gates,
                preflight=GatePreflight(
                    programs=gate_runner, jobs=resources.jobs, checkout=repo_root
                ),
                checkout=FilesystemCheckout(repo_root),
                replanner=resources.build_replan,
            ),
            "build.decompose": BuildDecomposeHandler(
                review_plan=BuildConfig.from_data(project.config).review_plan,
                planner=DecompositionPlanner(
                    shared_file_items=BuildConfig.from_data(project.config).shared_file_items,
                    shared_files=BuildConfig.from_data(project.config).shared_files,
                ),
                declared=declared_runner,
                specs=resources.design_specs,
                programs=gate_runner,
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
                declared=declared_runner,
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
                deploy=deploy_config,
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
                evaluator=DeploymentPlanEvaluator(),
            ),
            "ledger.rotate": LedgerRotateHandler(
                sealer=LedgerWindowSealer(
                    resources.ledger, PostgresLedgerSegmentStore(resources.orm)
                ),
                record=PostgresLedgerRotationRecord(resources.orm, resources.ledger),
                clock=clock,
            ),
            "deploy.cancel": DeployCancelHandler(
                ledgers={
                    Phase.DEPLOY: deploy_execute_ledger,
                    Phase.DEPLOY_DESIGN: deploy_design_ledger,
                    Phase.DEPLOY_EXECUTE: deploy_execute_ledger,
                    Phase.DEPLOY_REVIEW: resources.deploy_review_ledger,
                },
                jobs=resources.jobs,
                gates=resources.gates,
                projects=resources.projects,
                cloud_client=azure,
                clock=clock,
                spec_provider=deploy_state.load_spec,
                consent_provider=deploy_state.load_consent,
            ),
            "deploy.rollback": DeployRollbackHandler(
                ledger=resources.deploy_review_ledger,
                jobs=resources.jobs,
                gates=resources.gates,
                cloud_client=azure,
                spec_store=deploy_state,
                consent_provider=deploy_state.load_consent,
            ),
            "deploy.plan": DeployPlanHandler(
                # A plan may run in any deployment phase, so it records in the job's own.
                ledgers={
                    Phase.DEPLOY_DESIGN: deploy_design_ledger,
                    Phase.DEPLOY_EXECUTE: deploy_execute_ledger,
                    Phase.DEPLOY_REVIEW: resources.deploy_review_ledger,
                },
                cloud_client=azure,
                spec_provider=deploy_state.load_spec,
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
        handlers[BusDeadLetterHandler.BUS_DEAD_LETTER_KIND] = BusDeadLetterHandler(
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
            wake_lock=HostWakeLock(),
            log_scope=CorrelationLogContext(),
            jobs=resources.jobs,
            gates=resources.gates,
            handler=dispatcher,
            owner=owner,
            lease_for_kind=BootstrapSupport.lease_for_kind,
            gate_lock=gate_lock,
            logger=StructlogAppLogger(owner=owner),
            notifications=notifications,
            notification_config=project.config,
            tracer=tracer,
            metrics=metrics,
            telemetry_enabled=telemetry_enabled,
            sabbath=sabbath,
            eternity=eternity,
            eternity_recorder=EternityLedgerRecorder(
                ledger=resources.ledger,
                projects=resources.projects,
                clock=resources.clock,
                logger=StructlogAppLogger(owner=owner),
            ),
            gate_notices=gate_notices,
            defects=defects,
        )

    @staticmethod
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

    @staticmethod
    def migrations_dir() -> Path:
        """The directory the schema's migrations ship in: package data under
        `vibey/infrastructure/engine/db/migrations/`, so a source checkout, the image and an
        installed wheel read the same files. Derived in one place, `MigrationCatalog`,
        because two copies of this answer would drift silently -- and one did: while it was
        `parents[2] / "migrations"` from this file, the wheel shipped no migrations at all.

        A module-level function because every caller that wants the path alone -- the
        cluster preflight and the test suite's database restore -- already imports it."""
        return MigrationCatalog.packaged().directory

    @staticmethod
    @asynccontextmanager
    async def build_app(
        *,
        url: str | None = None,
        config: VibeyConfig | None = None,
        resources_factory: ResourcesFactoryInterface | None = None,
        loop_amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
        config_resolver: StartupConfigResolverInterface | None = None,
        surfaces_required: bool = True,
    ) -> AsyncIterator[AppResources]:
        factory = resources_factory or PostgresResourcesFactory(
            database_url=BootstrapSupport.database_url
        )
        bus_recompute: Callable[[], Coroutine[Any, Any, None]] | None = None
        bus_recomputer_task: asyncio.Task[None] | None = None
        telemetry_exporter: TelemetryExporterInterface | None = None
        surface_composition: SurfaceComposition | None = None
        loop_composition: LoopClientComposition | None = None
        queue_client: AmqpClientInterface | None = None
        try:
            resolved_config = config
            vibey_toml = Path("vibey.toml")
            skipped_toml = False
            if resolved_config is None:
                from vibey.infrastructure.engine.services.startup_config_resolver import (
                    StartupConfigResolver,
                )

                # `./vibey.toml` when there is one, else the environment alone (a cluster pod has no
                # file). A file that cannot be used is logged by the resolver; its [queue] table is
                # still read on its own below, so a skipped file cannot start the reaper on defaults
                # (#1108 review).
                resolver = config_resolver or StartupConfigResolver()
                resolved_config = resolver.resolve(Path.cwd())
                skipped_toml = resolver.skipped_file

            # Built once the config is resolved, because the buffer caps are declared keys
            # (`[telemetry] max_spans` / `max_samples`); nothing above this point uses either.
            telemetry_config = (
                resolved_config.telemetry if resolved_config is not None else TelemetryConfig()
            )
            telemetry_exporter = BootstrapSupport._build_telemetry_exporter(telemetry_config)
            telemetry_tracer = TelemetryTracer(
                max_spans=telemetry_config.max_spans, exporter=telemetry_exporter
            )
            telemetry_metrics = TelemetryMetrics(
                max_samples=telemetry_config.max_samples, exporter=telemetry_exporter
            )

            adapter_timeout = (
                resolved_config.surfaces.adapter_timeout_seconds
                if resolved_config is not None
                else Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS
            )
            # With no vibey.toml -- a cluster pod, whose working directory is the worktrees
            # volume -- the bus and the reaper's thresholds come from the environment alone,
            # which is where the chart renders them (ADR-0056). A malformed value raises.
            declared = (
                resolved_config
                if resolved_config is not None
                else ConfigLoader.environment_config().load()
            )
            bus_settings = declared.bus
            # The loop bus has its own connection, apart from the job queue's. With no URL
            # nothing is opened here; `service_mode` refuses when a worker is composed.
            invocation = EngineInvocationSettings.from_sources(declared, os.environ)
            loop_client: LoopClientInterface | None = None
            if invocation.mode == "service" and invocation.amqp_url:
                loop_composition = LoopClientComposition(
                    settings=invocation, clock=SystemClock(), amqp_factory=loop_amqp_factory
                )
                loop_client = await loop_composition.open()
            reap_settings: QueueReapConfigInterface = declared.queue.reap
            defect_settings: QueueDefectConfig = declared.queue.defect
            # A skipped vibey.toml leaves this at what the environment alone declares, and so at
            # the default -- a person waits for the reading -- unless the operator said otherwise.
            design_research_settings: DesignResearchConfig = declared.design.research
            design_corpus_settings: CorpusConfig = declared.design.corpus
            measure_settings: MeasureConfig = declared.measure
            if skipped_toml:
                # A vibey.toml the surfaces could not use is still the operator's word on the
                # reaper: its [queue] table is read on its own, and a malformed one fails the
                # start rather than falling back to an enabled reaper on defaults.
                queue_settings = ConfigLoader.queue_config().load(vibey_toml, environ=os.environ)
                reap_settings = queue_settings.reap
                defect_settings = queue_settings.defect
                # The same for [measure]: it names the ledger the fleet's measurements join.
                measure_settings = MeasureConfigLoader().load(vibey_toml, environ=os.environ)
            bus_inspector: BusInspectorPortInterface | None = None
            bus_port: BusPortInterface
            if bus_settings.url and bus_settings.username and bus_settings.password:
                from vibey.infrastructure.engine.models.bus_dispatch_selection import (
                    BusDispatchSelection,
                )
                from vibey.infrastructure.engine.services.bus_dispatch_adapter import (
                    BusDispatchAdapter,
                )
                from vibey.infrastructure.engine.services.rabbit_mq_bus_adapter import (
                    RabbitMqBusAdapter,
                )
                from vibey.infrastructure.engine.services.rabbit_mq_bus_inspector import (
                    RabbitMqBusInspector,
                )
                from vibey.infrastructure.engine.services.weekly_bus_dispatch_recomputer import (
                    WeeklyBusDispatchRecomputer,
                )

                base_bus: BusPortInterface = RabbitMqBusAdapter(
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

                # Started once persistence is open: a start that fails on the database
                # never touches the broker.
                bus_recompute = recompute_weekly
                bus_inspector = RabbitMqBusInspector(
                    url=bus_settings.url,
                    username=bus_settings.username,
                    password=bus_settings.password,
                    vhost=bus_settings.vhost,
                )
            else:
                from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus

                bus_port = InMemoryBus()

            # Before any repository or notifier exists, so a `queue` transport with no AMQP URL
            # fails the start at once (ADR-0047 §2). The bus has no lane: it is passed in.
            surface_composition = SurfaceComposition(
                config=resolved_config,
                environ=os.environ,
                clock=SystemClock(),
                logger=StructlogAppLogger(component="surfaces"),
            )
            try:
                selected = surface_composition.select(bus_port)
            except SurfaceTransportNotConfigured:
                if surfaces_required:
                    raise
                # A reader sends nothing, so it composes in-process adapters it never calls.
                direct = resolved_config and replace(
                    resolved_config,
                    surfaces=replace(resolved_config.surfaces, transport="direct"),
                )
                surface_composition = SurfaceComposition(
                    config=direct,
                    environ={**os.environ, "VIBEY_SURFACES_TRANSPORT": "direct"},
                    clock=SystemClock(),
                    logger=StructlogAppLogger(component="surfaces"),
                )
                selected = surface_composition.select(bus_port)
            # One meter for every caller of every surface, the notifier's included.
            surfaces = SurfaceMeter(clock=SystemClock(), instance=platform.node())

            notifications = NotificationService(
                messaging=surfaces.wrap("messaging", selected.messaging, MessagingPortInterface),
                messaging_room=resolved_config.messaging.room_id if resolved_config else None,
                email=surfaces.wrap("email", selected.email, EmailPortInterface),
                sms=surfaces.wrap("sms", selected.sms, SmsPortInterface),
                caller=surface_composition.caller,
            )
            queue_backend = QueueBackendResolver().resolve(declared, os.environ)
            queue_composition = (
                RabbitMqQueueComposition(queue_backend, clock=SystemClock())
                if queue_backend.backend == "rabbitmq"
                else None
            )
            async with factory.open(
                url,
                notifications=notifications,
                telemetry=telemetry_metrics,
                reap_thresholds=reap_settings.thresholds(),
            ) as store:
                if bus_recompute is not None:
                    bus_recomputer_task = asyncio.create_task(bus_recompute())
                projects, ledger, jobs, gates = (
                    store.projects,
                    store.ledger,
                    store.jobs,
                    store.gates,
                )
                wakeup = store.wakeup
                queue_consumer: QueueConsumerControlInterface = PostgresQueueConsumerControl()
                if queue_composition is not None:
                    queue = queue_composition.compose(store, telemetry_metrics)
                    jobs, gates, wakeup = queue.jobs, queue.gates, queue.wakeup
                    queue_consumer, queue_client = queue.consumer, queue.client
                engine_health_repo = store.engine_health_repo
                rotation_cursors = store.rotation_cursors
                gate_notice_store = store.gate_notice_store
                engine_health_service = EngineHealthService(engine_health_repo)
                design_specs = FileDesignSpecRepository(projects)
                conductor_preflight = ConductorPreflight(
                    health=engine_health_service,
                    feasibility=VibeyGhFeasibilityAdapter(),
                    probes=(
                        InformationProbe(
                            projects=projects,
                            specs=design_specs,
                            secrets=selected.secrets,
                            required_secrets=(
                                resolved_config.secrets.required if resolved_config else ()
                            ),
                        ),
                    ),
                )
                engine_selector = EngineSelector(
                    health_service=engine_health_service,
                    cursor_repository=rotation_cursors,
                    descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
                    evidence=EvidenceWeightsDeriver(
                        ledger=store.ledger,
                        recorder=store.build_ledger,
                        config=(
                            resolved_config.engines.evidence
                            if resolved_config
                            else EvidenceConfig()
                        ),
                        clock=SystemClock(),
                        logger=StructlogAppLogger(owner="evidence-weights"),
                    ),
                )
                rotation_handoff = RotationHandoffService(engine_selector)

                # Build engine adapters. Each one's pytest is routed to the test harness when
                # `[test_harness] route_engines` says so (sub-doctrine 8.e).
                harness_routing = HarnessRoutingEnvironment(
                    TestHarnessSettings.from_sources(resolved_config, os.environ)
                ).overlay()
                engine_adapters = {
                    desc.engine_id: LoopProcessAdapter(
                        descriptor=desc, routing_overlay=harness_routing
                    )
                    for desc in ClaudeloopLocalDescriptors.DEFAULT_DESCRIPTORS
                }

                clock = SystemClock()
                queue_reaper = QueueReaper(
                    store=store.queue_reap_store,
                    bus=bus_inspector,
                    config=reap_settings,
                    clock=clock,
                    logger=StructlogAppLogger(owner="queue-reaper"),
                )
                notice_settings = (
                    resolved_config.notifications
                    if resolved_config is not None
                    else NotificationsConfig()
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
                measurement_sources: tuple[MeasurementSourceInterface, ...] = (
                    JobQueueSampler(store.orm, clock=clock),
                    surfaces,
                )
                if queue_client is not None:
                    # The job rows are measured above; this is what the broker itself holds.
                    measurement_sources += (
                        RabbitMqQueueSampler(
                            queue_client,
                            (
                                QueueNames(queue_backend.prefix).dead_queue(),
                                *measure_settings.amqp_queues,
                            ),
                            clock=clock,
                        ),
                    )
                yield AppResources(
                    projects=projects,
                    jobs=jobs,
                    gates=gates,
                    ledger=ledger,
                    design_ledger=store.design_ledger,
                    design_specs=design_specs,
                    visual_inventories=FileVisualInventoryRepository(projects),
                    build_ledger=store.build_ledger,
                    review_ledger=store.review_ledger,
                    deploy_review_ledger=store.deploy_review_ledger,
                    engine_health_repo=engine_health_repo,
                    rotation_cursors=rotation_cursors,
                    engine_health_service=engine_health_service,
                    conductor_preflight=conductor_preflight,
                    engine_selector=engine_selector,
                    rotation_handoff=rotation_handoff,
                    engine_adapters=engine_adapters,
                    harness_routing=harness_routing,
                    handoffs=store.handoffs,
                    clock=clock,
                    notifications=notifications,
                    telemetry_tracer=telemetry_tracer,
                    telemetry_metrics=telemetry_metrics,
                    # Whatever port a surface is composed as -- the lane host's included -- is
                    # wrapped here, never bypassed, so every caller is measured (8.g, #664).
                    tracker=surfaces.wrap("tracker", selected.tracker, IssueTrackerPortInterface),
                    docs=surfaces.wrap("docs", selected.docs, DocsPortInterface),
                    secrets=surfaces.wrap("secrets", selected.secrets, SecretsPortInterface),
                    files=surfaces.wrap("files", selected.files, FilesPortInterface),
                    email=surfaces.wrap("email", selected.email, EmailPortInterface),
                    sms=surfaces.wrap("sms", selected.sms, SmsPortInterface),
                    messaging=surfaces.wrap(
                        "messaging", selected.messaging, MessagingPortInterface
                    ),
                    config_store=surfaces.wrap(
                        "config_store", selected.config_store, ConfigStorePortInterface
                    ),
                    cache=surfaces.wrap("cache", selected.cache, CachePortInterface),
                    bus=surfaces.wrap("bus", bus_port, BusPortInterface),
                    blob=surfaces.wrap("blob", selected.blob, BlobPortInterface),
                    blob_durable=DirectSurfaceFactory(resolved_config).is_real(SurfaceName.BLOB),
                    ledger_segments=store.ledger_segments,
                    siem=surfaces.wrap("siem", selected.siem, SiemPortInterface),
                    queue_priority=QueuePriorityService(
                        projects=projects,
                        jobs=jobs,
                        store=store.job_priorities,
                        grants=ProjectPriorityGrantReader(),
                        caller=ProcessCaller(),
                        clock=clock,
                    ),
                    project_budgets=ProjectBudgetService(
                        projects=projects,
                        ledger=ledger,
                        store=store.budgets,
                        gates=gates,
                        caller=ProcessCaller(),
                        clock=clock,
                    ),
                    project_config_refresh=ProjectConfigRefresh(
                        store=store.settings_store,
                        specs=design_specs,
                        budgets=ProjectBudgetService(
                            projects=projects,
                            ledger=ledger,
                            store=store.budgets,
                            gates=gates,
                            caller=ProcessCaller(),
                            clock=clock,
                        ),
                        caller=ProcessCaller(),
                    ),
                    build_replan=BuildReplan(store=store.settings_store, specs=design_specs),
                    deployment_starts=store.deployment_starts,
                    design_skip=DesignSkipService(
                        projects=projects,
                        ledger=store.design_ledger,
                        specs=design_specs,
                        store=store.design_skips,
                    ),
                    project_abandonment=ProjectAbandonment(
                        store=store.abandonments,
                        caller=ProcessCaller(),
                    ),
                    ultra=UltraControlService(
                        projects=projects,
                        ledger=ledger,
                        store=store.ultra_controls,
                        caller=ProcessCaller(),
                        clock=clock,
                        device=platform.node() or "unknown host",
                    ),
                    gate_answers=GateAnswerService(gates=gates, caller=ProcessCaller()),
                    wakeup=wakeup,
                    queue_consumer=queue_consumer,
                    integration_lock=store.integration_lock,
                    ledger_guard=store.ledger_guard,
                    measurements=BootstrapSupport.compose_measurements(
                        LedgerMeasurementSink(
                            ledger,
                            FleetLedgerProject(
                                store.orm, project_id=measure_settings.fleet_project_id
                            ),
                        ),
                        measure_settings,
                    ),
                    measure=measure_settings,
                    measurement_sources=measurement_sources,
                    ledger_search=store.ledger_search,
                    orm=store.orm,
                    pairing_ledger=store.pairing_ledger,
                    acp_session_repository=store.acp_session_repository,
                    web_audit=store.web_audit,
                    surface_operations=store.surface_operations,
                    surface_dead_letters=store.surface_dead_letters,
                    queue_reaper=queue_reaper,
                    queue_reap=reap_settings,
                    gate_notice_store=gate_notice_store,
                    job_failures=store.job_failures,
                    gate_reminder=gate_reminder,
                    gate_timeouts=GateTimeoutSweep(
                        gates=gates,
                        projects=projects,
                        answers=GateAnswerService(gates=gates, caller=ProcessCaller()),
                        clock=clock,
                        logger=StructlogAppLogger(owner="gate-timeout"),
                        interval_seconds=notice_settings.sweep_interval_seconds,
                    ),
                    ledger_rotation=LedgerRotationSweep(
                        projects=projects,
                        record=PostgresLedgerRotationRecord(store.orm, ledger),
                        jobs=jobs,
                        clock=clock,
                        logger=StructlogAppLogger(owner="ledger-rotation"),
                        interval_seconds=notice_settings.sweep_interval_seconds,
                    ),
                    queue_defect=defect_settings,
                    design_research=design_research_settings,
                    design_corpus=design_corpus_settings,
                    engine_dispatch_store=store.engine_dispatch_store,
                    failover_store=store.failover_store,
                    telemetry_exporter=telemetry_exporter,
                    loop_client=loop_client,
                    engine_invocation=invocation,
                    surface_client=selected.lane_client,
                    surface_caller=surface_composition.caller,
                )
        finally:
            if loop_composition is not None:
                await loop_composition.aclose()
            if queue_client is not None:
                await queue_client.close()
            if surface_composition is not None:
                await surface_composition.aclose()
            if telemetry_exporter is not None:
                # Flush what the batching processor and periodic reader still hold: the last
                # job's spans are exactly the ones an operator is looking for.
                telemetry_exporter.shutdown()
            if bus_recomputer_task is not None:
                bus_recomputer_task.cancel()
                with suppress(asyncio.CancelledError):
                    await bus_recomputer_task

    @staticmethod
    def acp_user_config() -> Path:
        """The user's own `vibey.toml`: in their configuration folder (`~/Library/Application
        Support/vibey` on macOS, `$XDG_CONFIG_HOME/vibey` elsewhere), the folder that already holds
        `supervisor.env`. What `vibey acp` may do outside the folder an editor opened -- load units,
        write client configs, install PostgreSQL -- is granted here, never by a project's file
        (ADR-0101)."""
        # A relative XDG_CONFIG_HOME would put "the user's" file inside whatever folder vibey runs
        # in -- a project's; `UserConfigFolder` refuses it, as `SupervisorHost` does for its paths.
        return UserConfigFolder(user_config_path).vibey_toml()

    @staticmethod
    def running_vibey() -> str | None:
        """The running install's own `vibey` launcher, absolute: the console script beside this
        interpreter. None when there is none. A unit or a client config vibey writes on its own
        runs this, never a configured path or a PATH lookup (ADR-0101)."""
        launcher = Path(sys.executable).parent / "vibey"
        return str(launcher) if launcher.is_file() and os.access(launcher, os.X_OK) else None

    @staticmethod
    def loops_bundle_settings() -> LoopsBundleSettings:
        """`[loops]`, read with the ADR-0101 trust rule over the on-disk table reader (SP-LOOPS).
        The person's path for `load` is `acp_user_config()`."""
        return LoopsBundleSettings(TomlTrustedTableReader())

    @staticmethod
    def run_inputs_settings_loader() -> RunInputsSettingsLoader:
        """`[inputs]`, read from the person's own file only over the on-disk table reader (SP-LOOPS
        Phase 3). The person's path for `load` is `acp_user_config()`."""
        return RunInputsSettingsLoader(TomlTrustedTableReader())

    @staticmethod
    def run_inputs_limits() -> RunInputsSettings:
        """`[inputs]` from the person's own `vibey.toml`, read when a BUILD run is given its inputs
        (so a change binds the next run, and a worker with no inputs to give reads nothing); a
        project's file is never heard on limits (fix round 1: R-B, R-H)."""
        return (
            BootstrapSupport.run_inputs_settings_loader()
            .load(BootstrapSupport.acp_user_config(), None)
            .settings
        )

    @staticmethod
    def run_inputs_root() -> Path:
        """Where every project's run inputs are stored by default: `inputs/` in the person's own
        state folder, one folder per project id, never inside a checkout (SP-LOOPS Phase 3, fix
        round 1: R-A). `[inputs] store_dir` names another folder (ADR-0105)."""
        return UserStateFolder(user_state_path).inputs()

    @staticmethod
    def run_inputs_location() -> InputStoreLocation:
        """`[inputs] store` and its keys, from the person's own `vibey.toml` only (ADR-0105)."""
        return (
            BootstrapSupport.run_inputs_settings_loader()
            .load(BootstrapSupport.acp_user_config(), None)
            .settings.store
        )

    @staticmethod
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

    @staticmethod
    def seaweedfs_input_store(
        location: InputStoreLocation,
        clock: ClockInterface | None = None,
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
                str(BootstrapSupport.acp_user_config()),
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
            client=client
            if client is not None
            else BootstrapSupport.run_inputs_http_client(location),
        )

    @staticmethod
    def run_inputs_store(
        resources: AppResources, location: InputStoreLocation | None = None
    ) -> InputStoreInterface:
        """The run input store `[inputs]` names (`location`, else `run_inputs_location()`): the
        hash-addressed store at `store_dir` or `run_inputs_root()`, or `seaweedfs_input_store`. The
        CLI and the worker both build their store here, so they cannot disagree about where inputs
        live (N7). Composition only."""
        where = location if location is not None else BootstrapSupport.run_inputs_location()
        if where.kind == "local":
            root = (
                Path(where.store_dir)
                if where.store_dir is not None
                else BootstrapSupport.run_inputs_root()
            )
            return HashAddressedInputStore(root, resources.clock, files=NoFollowFiles())
        return BootstrapSupport.seaweedfs_input_store(where, resources.clock)

    @staticmethod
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
            store=LazyInputStore(lambda: BootstrapSupport.run_inputs_store(resources, location)),
            projects=resources.projects,
            ledger=PostgresRunInputLedger(resources.ledger),
            clock=resources.clock,
            limits=limits,
            writer=NoFollowFiles(),
        )

    @staticmethod
    @asynccontextmanager
    async def run_inputs_app(
        settings: RunInputsSettings,
    ) -> AsyncIterator[RunInputsServiceInterface]:
        """`run_inputs_service` over a freshly opened app: what `vibey inputs` runs. Its store is the
        one `settings` names, the same file the limits came from."""
        async with BootstrapSupport.build_app() as resources:
            yield BootstrapSupport.run_inputs_service(resources, lambda: settings, settings.store)

    LOOPS_STORE: Final = "loops"

    """The loop capability store's folder, beside the person's own `vibey.toml` (SP-LOOPS Task 7)."""

    ENGINE_DISTRIBUTION: Final = "vibey-engine"

    @staticmethod
    def loops_table_reader() -> TomlTrustedTableReader:
        """The on-disk reader of one `vibey.toml` table, as `[loops]` commands read the person's own
        raw table before they change it (SP-LOOPS Task 7)."""
        return TomlTrustedTableReader()

    @staticmethod
    def loops_table_writer() -> TomlTrustedTableWriter:
        """The one writer of a `vibey.toml` table (comments outside it kept, 0600, atomic)."""
        return TomlTrustedTableWriter()

    @staticmethod
    def gate_log_dir(environ: Mapping[str, str] | None = None) -> Path:
        """`$XDG_STATE_HOME/vibey/gate-logs`, else under `~/.local/state`: outside every
        work tree and mounted folder, so gate code cannot plant anything in it."""
        env = os.environ if environ is None else environ
        state = env.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
        return Path(state) / "vibey" / "gate-logs"

    @staticmethod
    def loops_shipped_source(installed: InstalledDistributionsInterface | None = None) -> str:
        """What the marketplace in the installed wheel is locked as: the installed release,
        `vibey-engine <version>` from the package metadata (this module's version when vibey runs
        from a tree with no metadata). A build from git or a folder also names itself
        (`... build <commit>`), since its contents move without its version. An upgrade is a new
        source, so the shipped marketplace locks itself again; the same build with other content
        is a mismatch (SP-LOOPS Task 6)."""
        installed = installed or InstalledDistributions()
        name = BootstrapSupport.ENGINE_DISTRIBUTION
        source = f"{name} {installed.version(name) or VibeyVersion.CURRENT}"
        build = installed.build_identity(name)
        return source if build is None else f"{source} build {build}"

    @staticmethod
    def loops_shipped_root() -> Path:
        """The folder the shipped marketplace is read and locked from.

        Installed, it is the wheel's `vibey/infrastructure/skills/marketplace/`, whose manifest is the
        packaged rendering of the repository's root manifest (every plugin, SP-LOOPS Phase 3c). From a
        source checkout `vibey.bootstrap.skills.services.skill.Skill.marketplace_root()` is the repository
        root itself, whose manifest lists every plugin. The resolver's shipped lock covers only the
        manifest and the folders it lists (`CapabilityResolver._shipped_scope`), so the rest of the
        checkout is not read."""
        repository = Path(__file__).resolve().parents[5]
        try:
            return Skill.marketplace_root()
        except FileNotFoundError:
            # An install with no packaged marketplace: the repository root's, when it is there, is
            # still the shipped marketplace.
            if (repository / MarketplaceManifest.MANIFEST_PATH).is_file():
                return repository
            raise FileNotFoundError(
                f"no shipped marketplace: no packaged copy and {repository} carries no {MarketplaceManifest.MANIFEST_PATH}"
            ) from None

    @staticmethod
    def loops_marketplace_store(user_config: Path) -> MarketplaceStoreInterface:
        """The person's marketplace store, `<their configuration folder>/loops`: the lock, the
        fetched marketplaces and the run snapshots. `user_config` is `acp_user_config()`, never a
        project's file. git sources go through `GitMarketplaceFetcher`, absolute folders through
        `LocalMarketplaceCopier`; the shipped marketplace is `loops_shipped_root()`."""
        return MarketplaceStore(
            user_config.parent / BootstrapSupport.LOOPS_STORE,
            fetchers={"git": GitMarketplaceFetcher(), "local": LocalMarketplaceCopier()},
            shipped_root=BootstrapSupport.loops_shipped_root,
        )

    @staticmethod
    def loops_resolver(store: MarketplaceStoreInterface) -> CapabilityResolverInterface:
        """The resolver over `store`'s lock and snapshot folder, the shipped marketplace locked as
        `loops_shipped_source()`."""
        return CapabilityResolver(
            store.lock_path, store.snapshots, shipped_source=BootstrapSupport.loops_shipped_source()
        )

    @staticmethod
    def loops_config_lock() -> SidecarLockInterface:
        """The file lock `vibey loops` holds beside the person's `vibey.toml` while it reads, changes
        and writes `[loops]` (`.vibey.toml.flock`, a bounded wait)."""
        return SidecarLock()

    @staticmethod
    def loops_snapshot_pruner() -> SnapshotPruner:
        """What `vibey loops snapshots prune` removes old run snapshots with, what a BUILD run's
        folder is removed with when it ends, and what a worker sweeps with as it starts."""
        return SnapshotPruner()

    @staticmethod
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
        person = user_config if user_config is not None else BootstrapSupport.acp_user_config()
        store = BootstrapSupport.loops_marketplace_store(person)
        return LoopCapabilitiesService(
            settings=BootstrapSupport.loops_bundle_settings(),
            marketplaces=store,
            resolver=BootstrapSupport.loops_resolver(store),
            documents=SnapshotDocumentStore(),
            pruner=BootstrapSupport.loops_snapshot_pruner(),
            user_config=person,
            run_deadline=run_deadline
            if run_deadline is not None
            else BootstrapSupport._engine_run_deadline({}),
            logger=StructlogAppLogger(owner="loop-capabilities"),
            # A claudeloop run's `vibey-web` connector runs the `vibey` installed beside this one,
            # found the way the local runner finds it (SP-LOOPS Phase 6, Task 6).
            web_connector=WebConnector(VibeyCommand.vibey_command().resolve()),
        )

    @staticmethod
    def run_web_grants(run_deadline: timedelta, *, state_dir: Path | None = None) -> RunWebGrants:
        """Each BUILD run's web access (SP-LOOPS Phase 6, Task 5): the hub running on this computer,
        found in `state_dir` -- else the person's own `[hub] state_dir`, read from
        `acp_user_config()` as `vibey hub start` writes it there -- the way every client finds it,
        and the run's own web-only principal, minted into that folder's session registry with a token
        file in the run's own folder, expiring at `run_deadline` plus the margin (R4). Building it
        reads `[hub]` once and touches nothing else. Composition only."""
        if state_dir is None:
            state_dir = BootstrapSupport.acp_state_dir(BootstrapSupport.acp_user_config())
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

    @staticmethod
    def session_registry_sweep(*, state_dir: Path | None = None) -> SessionRegistrySweep:
        """The sweep of the session principals a crashed or killed worker never revoked (SP-LOOPS
        Phase 6, Task 7; R4): the registry in `state_dir` -- else the person's own `[hub] state_dir`,
        where `run_web_grants` mints them -- judged by the wall clock both mint and hub use. Building
        it reads `[hub]` once and touches nothing else. Composition only."""
        if state_dir is None:
            state_dir = BootstrapSupport.acp_state_dir(BootstrapSupport.acp_user_config())
        return SessionRegistrySweep(SessionRegistry(state_dir))

    @staticmethod
    def acp_state_dir(config_path: Path) -> Path:
        """Where `vibey acp` keeps its connect marker and setup lock: the hub's state directory
        (`[hub] state_dir` in the user's own `vibey.toml`), or its default when `[hub]` cannot be
        read -- the bootstrap still has a place for them, and the doctor says what is wrong."""
        try:
            return SettingsSupport.hub_settings().load(config_path).state_dir
        except ConfigError:
            return HubSettings().state_dir

    @staticmethod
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
        state_dir = BootstrapSupport.acp_state_dir(user_config)
        pinned = launcher if launcher is not None else BootstrapSupport.running_vibey()
        runner = ServiceManagerRunner(
            timeout_seconds=settings.bootstrap_timeout_seconds, uid=os.getuid()
        )
        host = SupervisorHost(
            SupervisorSupport.LAUNCHD if sys.platform == "darwin" else SupervisorSupport.SYSTEMD,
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
            start_hub=functools.partial(HubGateway.default_hub_starter, cwd=user_config.parent),
            roots=(Path.home(),),
        )
        return AcpMachine(
            connector=HostConnector(
                state_dir=state_dir,
                version=VibeyVersion.CURRENT,
                installer=HostInstaller(
                    which=lambda name: pinned, python_executable=sys.executable
                ),
            ),
            postgres=AcpPostgresInstaller(
                AcpCommandRunner(timeout_seconds=settings.install_timeout_seconds),
                probe_runner=AcpCommandRunner(timeout_seconds=settings.bootstrap_timeout_seconds),
            ),
            lock=BootstrapLock(state_dir),
            units=units,
            loader=ServiceLoader(host, runner, os.getuid(), euid=os.geteuid()),
            searxng=SearxngProvisioner(
                BootstrapSupport.searxng_runtime(settings),
                SearxngFiles.personal(user_config.parent),
                label=lambda: units.label(Supervisor.SEARXNG),
            ),
        )

    @staticmethod
    def acp_loop_services(user_config: Path) -> tuple[str, ...]:
        """The loop services `vibey acp` keeps running: what the user's own configuration and
        the units' environment file resolve to in service mode, never the editor's folder or
        environment (ADR-0101, vibey#1029). None when either cannot be read."""
        try:
            settings = SupervisorSettingsLoader().load(user_config)
            home = user_config.absolute().parent
            env_file = settings.env_file or str(
                SupervisorHost(
                    SupervisorSupport.LAUNCHD
                    if sys.platform == "darwin"
                    else SupervisorSupport.SYSTEMD,
                    home=Path.home(),
                    environ=os.environ,
                    uid=os.getuid(),
                    run=ServiceManagerRunner(timeout_seconds=1, uid=os.getuid()),
                ).default_env_file()
            )
            plan = ServedLoops().declared_plan(home / "vibey.toml", Path(env_file).expanduser())
        except (ValueError, ConfigError):
            return ()
        return tuple(check.loop_id.value for check in plan.loops)

    @staticmethod
    def searxng_stopped(
        units: ServiceUnitsInterface | None, searxng: SearxngProvisionerInterface | None, label: str
    ) -> bool:
        """Whether `label` is vibey's SearXNG unit and the person stopped it for good (`vibey acp
        unload`): the keep-alive then lets go of it (ADR-0102)."""
        if units is None or searxng is None:
            return False
        try:
            mine = units.label(Supervisor.SEARXNG)
        except ValueError:
            return False
        return label == mine and searxng.disabled()

    @staticmethod
    def searxng_runtime(settings: AcpSettings) -> ContainerRuntime:
        """podman, else docker from vibey's trusted folders, driven through the ACP process-group
        runner with `CONTAINER_VARIABLES` only (never a `DOCKER_HOST`): a pull bounded by `[acp] install_timeout_seconds`, every other
        command by `bootstrap_timeout_seconds` (ADR-0102)."""
        return ContainerRuntime(
            runner=AcpCommandRunner(
                timeout_seconds=settings.bootstrap_timeout_seconds,
                kept=ContainerRuntime.CONTAINER_VARIABLES,
            ),
            pull_runner=AcpCommandRunner(
                timeout_seconds=settings.install_timeout_seconds,
                kept=ContainerRuntime.CONTAINER_VARIABLES,
            ),
        )

    @staticmethod
    def searxng_serve(
        settings: AcpSettings, *, user_config: Path, unit: str | None = None
    ) -> SearxngServeInterface:
        """What the SearXNG unit runs: the person's record and settings, the runtime vibey finds,
        and the label `[supervisor] label_prefix` gives it in their own `vibey.toml` (ADR-0102);
        `unit` is the label the unit says it was loaded under. Building it touches nothing."""

        def label() -> str:
            return (
                f"{SupervisorSettingsLoader().load(user_config).label_prefix}.{Supervisor.SEARXNG}"
            )

        return SearxngServe(
            SearxngFiles.personal(user_config.parent),
            BootstrapSupport.searxng_runtime(settings),
            label=label,
            unit=unit,
        )

    @staticmethod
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
        fold_case: Callable[[str], bool] = FolderCase.folder_case().folds,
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
                functools.partial(
                    HubGateway.default_hub_starter, cwd=BootstrapSupport.acp_user_config().parent
                ),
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
                config_path=BootstrapSupport.acp_user_config,
                starter=router,
            ),
            tools=HostTools.host_tool_catalog(),
        )
        modes = AcpModes(settings)
        mapper = AcpUpdateMapper()
        gate_mapper = GatePermissionMapper.from_settings(settings)
        journal = AcpSessionJournal(hub, settings, channel, mapper)
        kept = AcpJournalingChannel(channel, journal, AcpSessionReplay.session_replay())
        gates = AcpGatePrompter(
            kept, hub, settings, modes, mapper, gate_mapper, HostTools.host_tool_catalog()
        )
        bootstrap: AcpBootstrapInterface | None = None
        if doctor_probes or connector is not None or postgres is not None or services:
            held = (
                lock
                if lock is not None
                else BootstrapLock(
                    BootstrapSupport.acp_state_dir(BootstrapSupport.acp_user_config())
                )
            )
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
                    stopped=functools.partial(BootstrapSupport.searxng_stopped, units, searxng),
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
                loop_services=functools.partial(
                    BootstrapSupport.acp_loop_services, BootstrapSupport.acp_user_config()
                ),
            )

        def new_turn() -> AcpPromptTurnInterface:
            return AcpPromptTurn(
                kept,
                hub,
                settings,
                modes,
                mapper,
                HubChat.hub_chat(),
                HostTools.host_tool_catalog(),
                gates,
            )

        return AcpAgent(
            channel,
            hub,
            settings,
            modes,
            mapper,
            HubChat.hub_chat(),
            HostTools.host_tool_catalog(),
            new_turn,
            feed=AcpLiveFeed(hub, channel, mapper, settings, gates=gate_mapper),
            journal=journal,
            version=VibeyVersion.CURRENT,
            new_id=lambda: str(uuid4()),
            bootstrap=bootstrap,
            # A session's folder matches its project's repository in another case only where the
            # folder's own volume folds case (asked of the volume, never assumed from the platform).
            fold_case=fold_case,
        )
