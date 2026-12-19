# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Application interfaces -- every seam implemented by infrastructure/ and
never imported from it.

One module per collaborator family, plus the DTOs that are part of a seam's
vocabulary. Nine structurally identical `*Ledger` Protocols collapsed into
`PhaseLedger`, five identical `ProjectTransitioner`s and four `ProjectStore`s
into one each, and two spec readers into `DesignSpecReader`: they were the
same seam re-declared beside every handler that needed it.
"""

from __future__ import annotations

from vibey.application.interfaces.azure import (
    AzureClientPort,
    AzureDiscoveryResult,
    AzureExecutionResult,
    AzureResourceStatus,
    CloudClientPort,
    DeploymentConsentStore,
    DeploymentSpecStore,
)
from vibey.application.interfaces.blob import BlobPort
from vibey.application.interfaces.budget_source_interface import (
    LedgerBudgetSourceInterface,
)
from vibey.application.interfaces.build import (
    BudgetSource,
    BuildCheckpoint,
    BuildProvisioner,
    BuildWorktrees,
    CheckoutLocator,
    CheckoutView,
    GateResult,
    GateRunner,
    IntegrationBranch,
    IntegrationLock,
    MergeOutcome,
    RetiredWorktrees,
    SkillsContextCompiler,
    SkillsContextResult,
    VerifyWorktrees,
    WorkPlanProducer,
)
from vibey.application.interfaces.bus import BusPort
from vibey.application.interfaces.cache import CachePort
from vibey.application.interfaces.class_contracts import (
    BuildDecomposeHandlerInterface,
    BuildImplementHandlerInterface,
    BuildIntegrateHandlerInterface,
    BuildVerifyHandlerInterface,
    DeployReviewDemoHandlerInterface,
    DeployReviewTriageHandlerInterface,
    DeploySynthesizeHandlerInterface,
    DesignInterviewHandlerInterface,
    DesignResearchHandlerInterface,
    EngineHealthRecordInterface,
    EnqueueRequestInterface,
    JobRecordInterface,
    ProjectRecordInterface,
    ReviewDemoHandlerInterface,
    RotationCursorInterface,
    RotationRecordingHandlerInterface,
    RunOutcomeInterface,
    SelectingEngineProviderInterface,
    SelectionInputsInterface,
    StandardLibraryLoggerInterface,
    VerifyIndependencePolicyInterface,
    VibeySkillsContextCompilerInterface,
)
from vibey.application.interfaces.config_store import ConfigStorePort
from vibey.application.interfaces.defect_triage import (
    DefectGateInterface,
    DefectTriageInterface,
    JobFailureHistory,
)
from vibey.application.interfaces.design import (
    ContextualResearchProvider,
    DesignProvider,
    DesignQuestionProvider,
    DesignSpecReader,
    DesignSpecRepository,
    ResearchProvider,
    SpecSynthesizer,
)
from vibey.application.interfaces.design_auto_accept import (
    DesignAcceptorInterface,
    DesignAutoAcceptInterface,
)
from vibey.application.interfaces.docs import DocsPort
from vibey.application.interfaces.driver import (
    DriverFailoverServiceInterface,
    DriverLedgerPort,
    DriverWorkspacePort,
    ProcessPort,
)
from vibey.application.interfaces.email import EmailPort
from vibey.application.interfaces.engine_dispatch import (
    EngineDispatchServiceInterface,
    EngineDispatchStorePort,
)
from vibey.application.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
    EngineFailoverGuardInterface,
    EngineFailoverProberInterface,
    EngineProbeWorkspaceInterface,
)
from vibey.application.interfaces.engines import (
    EngineAdapter,
    EngineHealthRepository,
    EngineHealthServiceInterface,
    EngineProvider,
    EngineSelectorInterface,
    RotationCursorRepository,
)
from vibey.application.interfaces.failover import (
    EngineFailoverServiceInterface,
    FailoverEventStore,
)
from vibey.application.interfaces.failover_handoff_gate_interface import (
    FailoverHandoffGateInterface,
)
from vibey.application.interfaces.files import FilesPort
from vibey.application.interfaces.gate_answer import GateAnswerServiceInterface
from vibey.application.interfaces.gate_auto_answers import GateAutoAnswerSweepInterface
from vibey.application.interfaces.gate_notices import (
    GateNoticeServiceInterface,
    GateNoticeStore,
    GateReminderInterface,
)
from vibey.application.interfaces.gate_timeouts import GateTimeoutSweepInterface
from vibey.application.interfaces.gates import (
    GateLookup,
    HumanGateRepository,
)
from vibey.application.interfaces.input_store_interface import InputStoreInterface
from vibey.application.interfaces.ledger import (
    BriefProducer,
    BuildLedger,
    DesignLedger,
    HandoffStore,
    LedgerRangeReader,
    LedgerReader,
    LedgerSearch,
    LedgerShardStore,
    LedgerSiteWriter,
    PhaseLedger,
    SpendMeteringLedgerInterface,
)
from vibey.application.interfaces.ledger_publication_interface import (
    InvalidLedgerShardInterface,
    LedgerExporterInterface,
    LedgerShardInterface,
    LedgerSiteBuilderInterface,
    LedgerSitePlanInterface,
    SearchTokenizerInterface,
    ShardHeaderInterface,
    ShardHoldingInterface,
)
from vibey.application.interfaces.local_install import (
    DependencyInstaller,
    LocalStackFactory,
    LocalStackInstallerInterface,
)
from vibey.application.interfaces.loop_capabilities_interface import (
    LoopCapabilitiesInterface,
    LoopMarketplacesInterface,
    LoopSnapshotRemoverInterface,
)
from vibey.application.interfaces.loops import LoopCatalogInterface
from vibey.application.interfaces.loops_bundle_settings_interface import (
    LoopsBundleSettingsInterface,
)
from vibey.application.interfaces.media import (
    MediaAssetStore,
    MediaCursorStore,
    MediaPromptStore,
    MediaProvider,
    MediaProviderCatalog,
    MediaReviewStore,
    MediaSpendRecorder,
)
from vibey.application.interfaces.messaging import MessagingPort
from vibey.application.interfaces.observability import (
    Logger,
    NotificationSink,
    RepositoryTelemetry,
    TelemetryMetrics,
    TelemetrySpan,
    TelemetryTracer,
)
from vibey.application.interfaces.preflight_interface import (
    ConductorPreflightInterface,
    FeasibilityAssessmentInterface,
    PreflightHealthServiceInterface,
    RunFeasibilityEvaluatorInterface,
    StartupPreflightReportInterface,
)
from vibey.application.interfaces.project_abandonment import (
    ProjectAbandonmentInterface,
    ProjectAbandonmentStore,
)
from vibey.application.interfaces.project_budget import (
    OpenGateReader,
    ProjectBudgetServiceInterface,
    ProjectBudgetStore,
)
from vibey.application.interfaces.projects import (
    ProjectLookup,
    ProjectReader,
    ProjectStore,
    ProjectTransitioner,
)
from vibey.application.interfaces.publish import PublisherInterface
from vibey.application.interfaces.queue import (
    Defer,
    Failure,
    JobHandler,
    JobHandlerFactory,
    JobReadyNotifier,
    JobRepository,
    Outcome,
    Park,
    Success,
)
from vibey.application.interfaces.queue_priority import (
    CallerIdentity,
    JobPriorityStore,
    PriorityGrantReader,
    QueuePriorityServiceInterface,
)
from vibey.application.interfaces.queue_reap import (
    BusDeadLetterGateInterface,
    BusDeadLetterHandlerInterface,
    BusInspectorPort,
    DeliveryExhaustedGateInterface,
    QueueReaperInterface,
    QueueReapStore,
)
from vibey.application.interfaces.remote_command import (
    RemoteCommandServiceInterface,
    RemoteWorkflowForge,
)
from vibey.application.interfaces.research_gaps import ResearchGapRecordsInterface
from vibey.application.interfaces.review import (
    AutomatedFinding,
    AutomatedReviewRunner,
    ReviewArtifactWriter,
)
from vibey.application.interfaces.rotation_seed_interface import (
    RotationSeed,
    RotationSeedServiceInterface,
)
from vibey.application.interfaces.run_folder_writer_interface import RunFolderWriterInterface
from vibey.application.interfaces.run_input_ledger_interface import RunInputLedgerInterface
from vibey.application.interfaces.run_inputs_interface import RunInputsInterface
from vibey.application.interfaces.run_inputs_settings_interface import (
    RunInputsSettingsLoaderInterface,
)
from vibey.application.interfaces.run_web_grants_interface import (
    HubLocatorInterface,
    RunWebGrantsInterface,
)
from vibey.application.interfaces.sabbath import SabbathGateInterface
from vibey.application.interfaces.secrets import SecretsPort
from vibey.application.interfaces.session_registry_sweep_interface import (
    SessionPrincipalListingInterface,
    SessionRegistrySweepInterface,
)
from vibey.application.interfaces.session_token_lookup_interface import (
    SessionTokenLookupInterface,
)
from vibey.application.interfaces.session_web_principals_interface import (
    SessionPrincipalRegistryInterface,
    SessionTokenFilesInterface,
    SessionTokenSourceInterface,
    SessionWebPrincipalsInterface,
)
from vibey.application.interfaces.siem import SiemPort
from vibey.application.interfaces.sms import SmsPort
from vibey.application.interfaces.state_sync import (
    StateCipher,
    StateRemote,
    StateStore,
    StateSyncServiceInterface,
)
from vibey.application.interfaces.system import (
    Clock,
)
from vibey.application.interfaces.tracker import IssueTrackerPort
from vibey.application.interfaces.trusted_table_reader_interface import (
    TrustedTableReaderInterface,
)
from vibey.application.interfaces.ultra_control import (
    UltraControlServiceInterface,
    UltraControlStore,
)
from vibey.application.interfaces.visual import (
    VisualInventoryProducer,
    VisualInventoryRepository,
)
from vibey.application.interfaces.web_connector_interface import WebConnectorInterface
from vibey.application.interfaces.worker_interface import (
    MultiProjectWorkerInterface,
    WorkerLoopInterface,
)

__all__ = [
    "StateCipher",
    "StateRemote",
    "StateStore",
    "StateSyncServiceInterface",
    "RemoteCommandServiceInterface",
    "RunFolderWriterInterface",
    "RunInputLedgerInterface",
    "RunInputsInterface",
    "RunInputsSettingsLoaderInterface",
    "RemoteWorkflowForge",
    "DefectGateInterface",
    "ResearchGapRecordsInterface",
    "DefectTriageInterface",
    "JobFailureHistory",
    "GateNoticeServiceInterface",
    "GateNoticeStore",
    "GateReminderInterface",
    "DesignAcceptorInterface",
    "DesignAutoAcceptInterface",
    "GateAutoAnswerSweepInterface",
    "PublisherInterface",
    "GateTimeoutSweepInterface",
    "Logger",
    "NotificationSink",
    "RepositoryTelemetry",
    "TelemetryMetrics",
    "TelemetrySpan",
    "TelemetryTracer",
    "TrustedTableReaderInterface",
    "AutomatedFinding",
    "AutomatedReviewRunner",
    "DependencyInstaller",
    "LocalStackFactory",
    "LocalStackInstallerInterface",
    "AzureClientPort",
    "CloudClientPort",
    "DeploymentConsentStore",
    "DeploymentSpecStore",
    "AzureDiscoveryResult",
    "AzureExecutionResult",
    "AzureResourceStatus",
    "BuildDecomposeHandlerInterface",
    "BuildImplementHandlerInterface",
    "BuildIntegrateHandlerInterface",
    "BuildVerifyHandlerInterface",
    "BriefProducer",
    "BudgetSource",
    "SkillsContextCompiler",
    "SkillsContextResult",
    "BuildLedger",
    "BuildProvisioner",
    "BuildCheckpoint",
    "BuildWorktrees",
    "RetiredWorktrees",
    "Clock",
    "ConductorPreflightInterface",
    "Defer",
    "DesignLedger",
    "DesignProvider",
    "DesignQuestionProvider",
    "DesignInterviewHandlerInterface",
    "DesignResearchHandlerInterface",
    "DesignSpecReader",
    "DesignSpecRepository",
    "EngineAdapter",
    "EngineDispatchServiceInterface",
    "EngineDispatchStorePort",
    "EngineFailoverCoordinatorInterface",
    "EngineFailoverGuardInterface",
    "EngineFailoverProberInterface",
    "EngineHealthRepository",
    "EngineHealthServiceInterface",
    "EngineHealthRecordInterface",
    "EngineProvider",
    "EngineSelectorInterface",
    "RotationCursorRepository",
    "Failure",
    "FeasibilityAssessmentInterface",
    "CheckoutLocator",
    "CheckoutView",
    "GateResult",
    "GateRunner",
    "HandoffStore",
    "GateLookup",
    "HumanGateRepository",
    "IntegrationBranch",
    "IntegrationLock",
    "JobHandler",
    "JobHandlerFactory",
    "JobRecordInterface",
    "CallerIdentity",
    "JobPriorityStore",
    "PriorityGrantReader",
    "JobReadyNotifier",
    "JobRepository",
    "QueuePriorityServiceInterface",
    "BusDeadLetterGateInterface",
    "BusDeadLetterHandlerInterface",
    "BusInspectorPort",
    "DeliveryExhaustedGateInterface",
    "QueueReaperInterface",
    "QueueReapStore",
    "LedgerExporterInterface",
    "InvalidLedgerShardInterface",
    "LedgerBudgetSourceInterface",
    "LedgerRangeReader",
    "LedgerReader",
    "LedgerSearch",
    "LedgerShardInterface",
    "LedgerShardStore",
    "LedgerSiteBuilderInterface",
    "LedgerSitePlanInterface",
    "LedgerSiteWriter",
    "InputStoreInterface",
    "LoopCapabilitiesInterface",
    "LoopCatalogInterface",
    "LoopMarketplacesInterface",
    "LoopSnapshotRemoverInterface",
    "LoopsBundleSettingsInterface",
    "MergeOutcome",
    "Outcome",
    "Park",
    "PhaseLedger",
    "OpenGateReader",
    "ProjectAbandonmentInterface",
    "ProjectAbandonmentStore",
    "ProjectBudgetServiceInterface",
    "GateAnswerServiceInterface",
    "ProjectBudgetStore",
    "DriverFailoverServiceInterface",
    "DriverLedgerPort",
    "DriverWorkspacePort",
    "EngineFailoverServiceInterface",
    "EngineProbeWorkspaceInterface",
    "FailoverEventStore",
    "FailoverHandoffGateInterface",
    "ProcessPort",
    "UltraControlServiceInterface",
    "UltraControlStore",
    "ProjectLookup",
    "ProjectReader",
    "ProjectStore",
    "ProjectRecordInterface",
    "ProjectTransitioner",
    "PreflightHealthServiceInterface",
    "ContextualResearchProvider",
    "ResearchProvider",
    "RunFeasibilityEvaluatorInterface",
    "ReviewArtifactWriter",
    "ReviewDemoHandlerInterface",
    "RotationCursorInterface",
    "RotationRecordingHandlerInterface",
    "RunOutcomeInterface",
    "SabbathGateInterface",
    "SearchTokenizerInterface",
    "SelectingEngineProviderInterface",
    "SelectionInputsInterface",
    "ShardHoldingInterface",
    "ShardHeaderInterface",
    "SpecSynthesizer",
    "SpendMeteringLedgerInterface",
    "StandardLibraryLoggerInterface",
    "StartupPreflightReportInterface",
    "Success",
    "VerifyWorktrees",
    "VerifyIndependencePolicyInterface",
    "VibeySkillsContextCompilerInterface",
    "VisualInventoryProducer",
    "VisualInventoryRepository",
    "MultiProjectWorkerInterface",
    "WorkerLoopInterface",
    "WorkPlanProducer",
    "DeployReviewDemoHandlerInterface",
    "DeployReviewTriageHandlerInterface",
    "DeploySynthesizeHandlerInterface",
    "EnqueueRequestInterface",
    "IssueTrackerPort",
    "DocsPort",
    "SecretsPort",
    "FilesPort",
    "EmailPort",
    "SmsPort",
    "MessagingPort",
    "ConfigStorePort",
    "CachePort",
    "BusPort",
    "BlobPort",
    "SiemPort",
    "SessionPrincipalListingInterface",
    "SessionPrincipalRegistryInterface",
    "SessionRegistrySweepInterface",
    "SessionTokenFilesInterface",
    "SessionTokenLookupInterface",
    "SessionTokenSourceInterface",
    "SessionWebPrincipalsInterface",
    "HubLocatorInterface",
    "RotationSeed",
    "RotationSeedServiceInterface",
    "RunWebGrantsInterface",
    "WebConnectorInterface",
    "MediaAssetStore",
    "MediaCursorStore",
    "MediaProvider",
    "MediaPromptStore",
    "MediaReviewStore",
    "MediaProviderCatalog",
    "MediaSpendRecorder",
]
