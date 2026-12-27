# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.blob_config import BlobConfig
from vibey.domain.engine.models.budget_config import BudgetConfig
from vibey.domain.engine.models.build_config import BuildConfig
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.cache_config import CacheConfig
from vibey.domain.engine.models.config_store_config import ConfigStoreConfig
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.design_config import DesignConfig
from vibey.domain.engine.models.docs_config import DocsConfig
from vibey.domain.engine.models.email_config import EmailConfig
from vibey.domain.engine.models.engines_config import EnginesConfig
from vibey.domain.engine.models.files_config import FilesConfig
from vibey.domain.engine.models.isolation_config import IsolationConfig
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.phases_config import PhasesConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.provision_config import ProvisionConfig
from vibey.domain.engine.models.queue_config import QueueConfig
from vibey.domain.engine.models.qwenloop_config import QwenloopConfig
from vibey.domain.engine.models.secrets_config import SecretsConfig
from vibey.domain.engine.models.siem_config import SiemConfig
from vibey.domain.engine.models.sms_config import SmsConfig
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.telemetry_config import TelemetryConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.visual_config import VisualConfig
from vibey.domain.engine.services.engine_dispatch_config import EngineDispatchConfig
from vibey.domain.engine.services.features_config import FeaturesConfig
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.notifications_config import NotificationsConfig
from vibey.domain.engine.services.publish_config import PublishConfig
from vibey.domain.engine.services.test_harness_config import TestHarnessConfig


@dataclass(frozen=True, slots=True)
class VibeyConfig:
    project: ProjectConfig
    isolation: IsolationConfig = field(default_factory=IsolationConfig)
    budget: BudgetConfig = field(default_factory=BudgetConfig)
    engines: EnginesConfig = field(default_factory=EnginesConfig)
    phases: PhasesConfig = field(default_factory=PhasesConfig)
    provision: ProvisionConfig = field(default_factory=ProvisionConfig)
    deploy: DeployConfig = field(default_factory=DeployConfig)
    notifications: NotificationsConfig = field(default_factory=NotificationsConfig)
    telemetry: TelemetryConfig = field(default_factory=TelemetryConfig)
    features: FeaturesConfig = field(default_factory=FeaturesConfig)
    qwenloop: QwenloopConfig = field(default_factory=QwenloopConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    docs: DocsConfig = field(default_factory=DocsConfig)
    secrets: SecretsConfig = field(default_factory=SecretsConfig)
    files: FilesConfig = field(default_factory=FilesConfig)
    email: EmailConfig = field(default_factory=EmailConfig)
    sms: SmsConfig = field(default_factory=SmsConfig)
    messaging: MessagingConfig = field(default_factory=MessagingConfig)
    config_store: ConfigStoreConfig = field(default_factory=ConfigStoreConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    bus: BusConfig = field(default_factory=BusConfig)
    blob: BlobConfig = field(default_factory=BlobConfig)
    siem: SiemConfig = field(default_factory=SiemConfig)
    surfaces: SurfacesConfig = field(default_factory=SurfacesConfig)
    queue: QueueConfig = field(default_factory=QueueConfig)
    design: DesignConfig = field(default_factory=DesignConfig)
    build: BuildConfig = field(default_factory=BuildConfig)
    engine_dispatch: EngineDispatchConfig = field(default_factory=EngineDispatchConfig)
    publish: PublishConfig = field(default_factory=PublishConfig)
    media: MediaConfig = field(default_factory=MediaConfig)
    visual: VisualConfig = field(default_factory=VisualConfig)
    loop_services: LoopServicesConfig = field(default_factory=LoopServicesConfig)
    test_harness: TestHarnessConfig = field(default_factory=TestHarnessConfig)
    measure: MeasureConfig = field(default_factory=MeasureConfig)
    ledger: LedgerRotationPolicy = field(default_factory=LedgerRotationPolicy)
