# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import tomllib
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from vibey.domain.engine.models.blob_config import BlobConfig
from vibey.domain.engine.models.budget_config import BudgetConfig
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.cache_config import CacheConfig
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.config_store_config import ConfigStoreConfig
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.docs_config import DocsConfig
from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.models.email_config import EmailConfig
from vibey.domain.engine.models.files_config import FilesConfig
from vibey.domain.engine.models.isolation_config import IsolationConfig
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.notification_webhook_config import NotificationWebhookConfig
from vibey.domain.engine.models.phase_config import PhaseConfig
from vibey.domain.engine.models.phases_config import PhasesConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.provision_config import ProvisionConfig
from vibey.domain.engine.models.qwenloop_config import QwenloopConfig
from vibey.domain.engine.models.secrets_config import SecretsConfig
from vibey.domain.engine.models.siem_config import SiemConfig
from vibey.domain.engine.models.sms_config import SmsConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.image_reference import ImageReference
from vibey.domain.engine.services.interfaces.config_interface import ConfigInterface
from vibey.domain.engine.services.vm_template_reference import VmTemplateReference

if TYPE_CHECKING:
    from vibey.domain.engine.models.engines_config import EnginesConfig
    from vibey.domain.engine.models.otlp_config import OtlpConfig
    from vibey.domain.engine.models.telemetry_config import TelemetryConfig
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.domain.engine.services.features_config import FeaturesConfig
    from vibey.domain.engine.services.notifications_config import NotificationsConfig
    from vibey.domain.engine.services.test_harness_config import TestHarnessConfig


class Config(ConfigInterface):
    """Parsing and validation of the vibey.toml schema.

    Pure: this module accepts already-loaded TOML text or a dict and returns
    either a validated ``VibeyConfig`` or a list of ``ConfigError``s. It never
    touches the filesystem — reading the file is an infrastructure concern.
    """

    VALID_ISOLATION_LEVELS = ("worktree", "container", "vm")

    VALID_EFFORTS = ("trivial", "low", "standard", "high", "max")

    DEFAULT_ENGINES = ("claudeloop",)

    # The sovereign engines' [features] switch keys (ADR-0015). claudeloop-local has none: it
    # is a paidloop adapter, declared in [engines].enabled (ADR-0137, sub-doctrine 8.b).
    LOCAL_ENGINE_FEATURES = {
        "gptossloop": "gptossloop",
        "qwenloop": "qwenloop",
    }

    LOCAL_ENGINES_ON_BY_DEFAULT: frozenset[str] = frozenset()

    KNOWN_ENGINES = (
        "claudeloop",
        "codexloop",
        "gptossloop",
        "qwenloop",
        "claudeloop-local",
    )

    _SWITCH_HINTS = {
        "qwenloop": (
            " -- qwenloop runs a Qwen model since ADR-0064; the gpt-oss engine it used to be is "
            "gptossloop, switched on by its own feature"
        ),
    }

    DEFAULT_CLAUDELOOP_LOCAL_PROFILE = "local"

    DEFAULT_LOCAL_CONTEXT_WINDOW = 32_768

    DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS = 10

    DEFAULT_SURFACE_TRANSPORT = "direct"

    DEFAULT_TELEMETRY_MAX_SPANS = 10_000

    DEFAULT_TELEMETRY_MAX_SAMPLES = 1_000

    SURFACE_ADAPTER_TIMEOUT_BOUNDS = (1, 600)

    OTLP_PROTOCOLS = ("http/protobuf", "grpc")

    DEFAULT_OTLP_HEADERS_ENV = "OTEL_EXPORTER_OTLP_HEADERS"

    DEFAULT_OTLP_SERVICE_NAME = "vibey"

    DEFAULT_OTLP_METRIC_INTERVAL_SECONDS = 60

    DEFAULT_OTLP_TIMEOUT_SECONDS = 10

    QUEUE_BACKENDS: tuple[str, ...] = ("postgres", "rabbitmq")

    ENGINE_INVOCATIONS: tuple[str, ...] = ("subprocess", "service")

    _BUS_PREFIX = re.compile(r"[a-z][a-z0-9_-]{0,31}")

    VISUAL_KEYS = ("max_regenerations", "max_feedback_chars", "require_assets_accepted")

    DEFAULT_VISUAL_MAX_REGENERATIONS = 3

    DEFAULT_VISUAL_MAX_FEEDBACK_CHARS = 2000

    MEDIA_MODES = ("local_first",)

    MEDIA_MODALITY_NAMES = ("image", "audio", "video")

    BUILTIN_MEDIA_PROVIDER = "placeholder"

    """The sovereign default media provider: always present, never needing a declaration
(sub-doctrine 8.b). Its table takes a `weight` and nothing else."""

    DEFAULT_MEDIA_POLL_SECONDS = 30

    MEDIA_PROVIDER_KEYS = (
        "url",
        "weight",
        "modalities",
        "output_formats",
        "external",
        "declared_paid",
        "cost_per_unit",
        "region",
        "retention_policy",
        "safety_policy",
        "long_running",
        "reference_input_limit",
        "token_env",
    )

    MEDIA_KEYS = (
        "mode",
        "generate",
        "allow_external",
        "max_cost_per_unit",
        "poll_seconds",
        "providers",
    )

    _MEDIA_PROVIDER_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")

    _ENV_NAME = re.compile(r"[A-Z_][A-Z0-9_]*")

    MEDIA_SECRET_VARIABLE_PREFIX = "VIBEY_MEDIA_"  # nosec B105 - a name prefix, not a secret

    """The only environment variables a provider's ``token_env`` may name."""

    @staticmethod
    def _is_loopback_url(url: str) -> bool:
        parts = urlsplit(url)
        return parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1")

    @staticmethod
    def _media_token_variable(provider_id: str) -> str:
        """The one environment variable a provider's token may come from: derived from its id,
        so a provider cannot be pointed at another provider's secret."""
        return f"{Config.MEDIA_SECRET_VARIABLE_PREFIX}{provider_id.upper().replace('-', '_')}_TOKEN"

    ENGINE_DISPATCH_MODES = ("singleton", "hybrid", "auto")

    """`[engines] mode` (ADR-0079): today's tier-first selection, paid overflow onto a saturated
local tier, or a choice between the two from a recorded measurement."""

    DEFAULT_ENGINE_DISPATCH_MODE = "auto"

    DEFAULT_LOCAL_ENGINE_SLOTS = 1

    """A local engine's concurrent slots when none are declared: Ollama serves one request at
a time unless `OLLAMA_NUM_PARALLEL` says otherwise, so one is what the default host has."""

    DEFAULT_PAID_ENGINE_SLOTS = 2

    DEFAULT_OVERFLOW_AFTER_SECONDS = 600

    DEFAULT_PAID_DAILY_CAP = 10

    DEFAULT_SLOT_POLL_SECONDS = 30

    DEFAULT_AUTO_WINDOW_HOURS = 168

    DEFAULT_AUTO_MIN_SESSIONS = 20

    DEFAULT_AUTO_MIN_CONTENTION = 0.25

    DEFAULT_AUTO_MAX_AGE_HOURS = 24

    ENGINE_DISPATCH_KEYS = (
        "mode",
        "overflow_after_seconds",
        "paid_daily_cap",
        "slot_poll_seconds",
        "slots",
        "auto_window_hours",
        "auto_min_sessions",
        "auto_min_contention",
        "auto_max_age_hours",
    )

    """The `[engines]` keys hybrid dispatch reads. The rest of `[engines]` -- the pool, its
weights, claudeloop-local's profile -- is not dispatch's, and is never read here."""

    PUBLISH_MODES = ("off", "interview", "auto")

    PUBLISH_VISIBILITIES = ("private", "public")

    _SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")

    """A branch, remote or owner name that cannot be read as a command-line option and holds no
space, quote or shell character: it is passed to `git` and `gh` as an argument."""

    @staticmethod
    def parse_toml_string(text: str) -> dict[str, Any]:
        return tomllib.loads(text)

    @staticmethod
    def _require(table: dict[str, Any], key: str, path: str, type_: type) -> Any:
        if key not in table:
            raise ConfigError(path, f"missing required field {key!r}")
        value = table[key]
        if not isinstance(value, type_):
            raise ConfigError(
                path, f"{key!r} must be a {type_.__name__}, got {type(value).__name__}"
            )
        return value

    @staticmethod
    def _optional(table: dict[str, Any], key: str, path: str, type_: type, default: Any) -> Any:
        if key not in table:
            return default
        value = table[key]
        if not isinstance(value, type_):
            raise ConfigError(
                path, f"{key!r} must be a {type_.__name__}, got {type(value).__name__}"
            )
        return value

    @staticmethod
    def _parse_project(data: dict[str, Any]) -> ProjectConfig:
        table = Config._optional(data, "project", "project", dict, {})
        if "name" not in table:
            raise ConfigError("project.name", "missing required field 'name'")
        return ProjectConfig(
            name=Config._require(table, "name", "project.name", str),
            repo=Config._optional(table, "repo", "project.repo", str, "."),
            max_cycles=Config._optional(table, "max_cycles", "project.max_cycles", int, 10),
            strict_loopback=Config._optional(
                table, "strict_loopback", "project.strict_loopback", bool, False
            ),
        )

    @staticmethod
    def _parse_isolation(data: dict[str, Any]) -> IsolationConfig:
        table = Config._optional(data, "isolation", "isolation", dict, {})
        level = Config._optional(table, "level", "isolation.level", str, "worktree")
        if level not in Config.VALID_ISOLATION_LEVELS:
            raise ConfigError(
                "isolation.level", f"must be one of {Config.VALID_ISOLATION_LEVELS}, got {level!r}"
            )
        egress = Config._optional(table, "egress", "isolation.egress", list, [])
        try:
            EgressPolicy.parse(egress)
        except EgressRuleError as error:
            raise ConfigError("isolation.egress", str(error)) from error
        image = Config._optional(table, "image", "isolation.image", str, "")
        gate_image = Config._optional(table, "gate_image", "isolation.gate_image", str, "")
        if level == "container":
            # No default image: which tools a job needs is the project's call, and a guessed one
            # would run engine code from an image nobody chose.
            for key, value in (("image", image), ("gate_image", gate_image)):
                if not value.strip():
                    raise ConfigError(
                        f"isolation.{key}", "is required when isolation.level is container"
                    )
                try:
                    ImageReference.check(value.strip())
                except ValueError as error:
                    raise ConfigError(f"isolation.{key}", str(error)) from error
        vm_template = Config._optional(
            table, "vm_template", "isolation.vm_template", str, ""
        ).strip()
        if level == "vm":
            # No default template for the same reason as no default image: the guest's tools are
            # the project's call, and Lima never fetches one the operator did not name.
            if not vm_template:
                raise ConfigError("isolation.vm_template", "is required when isolation.level is vm")
            try:
                VmTemplateReference.check(vm_template)
            except ValueError as error:
                raise ConfigError("isolation.vm_template", str(error)) from error
        vm_limactl = Config._optional(
            table, "vm_limactl", "isolation.vm_limactl", str, "limactl"
        ).strip()
        if not vm_limactl or vm_limactl.startswith("-") or "\x00" in vm_limactl:
            raise ConfigError(
                "isolation.vm_limactl", "must be a command name or path, not an option"
            )
        sizes = {}
        for key, default in (("vm_cpus", 2), ("vm_memory_gib", 4), ("vm_disk_gib", 20)):
            size = Config._optional(table, key, f"isolation.{key}", int, default)
            if isinstance(size, bool) or size < 1:
                raise ConfigError(f"isolation.{key}", "must be a whole number of at least 1")
            sizes[key] = size
        return IsolationConfig(
            level=level,
            allow_push=Config._optional(table, "allow_push", "isolation.allow_push", bool, False),
            egress=tuple(egress),
            image=image.strip(),
            gate_image=gate_image.strip(),
            vm_template=vm_template,
            vm_limactl=vm_limactl,
            **sizes,
        )

    @staticmethod
    def _parse_budget(data: dict[str, Any]) -> BudgetConfig:
        table = Config._optional(data, "budget", "budget", dict, {})
        return BudgetConfig(
            max_dollars_per_cycle=table.get("max_dollars_per_cycle"),
            max_dollars_total=table.get("max_dollars_total"),
            max_turns_per_item=table.get("max_turns_per_item"),
        )

    @staticmethod
    def _unknown_engine(engine: str) -> str:
        # A function rather than a method: it is the one sentence three parsers share, and
        # this module's parsers are all module-level functions over the raw TOML dict.
        return f"unknown engine {engine!r}{Engine.RETIRED_ENGINES.get(engine, '')}"

    @staticmethod
    def _parse_engines(data: dict[str, Any], features: FeaturesConfig) -> EnginesConfig:
        from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
        from vibey.domain.engine.models.engines_config import EnginesConfig
        from vibey.domain.engine.models.evidence_config import EvidenceConfig

        table = Config._optional(data, "engines", "engines", dict, {})
        # A local engine that is on by default stays in the pool unless its own switch is
        # declared off. None are today; the loop keeps that rule for when one is.
        on_by_default = tuple(
            engine
            for engine in sorted(Config.LOCAL_ENGINES_ON_BY_DEFAULT)
            if features.enables(engine)
        )
        enabled = Engine.expand_loop_keywords(
            Config._optional(
                table, "enabled", "engines.enabled", list, list(Config.DEFAULT_ENGINES)
            )
        )
        for default in on_by_default:
            if default not in enabled:
                enabled = (*enabled, default)
        for engine in enabled:
            if engine not in Config.KNOWN_ENGINES:
                raise ConfigError("engines.enabled", Config._unknown_engine(engine))
        weights = dict(Config._optional(table, "weights", "engines.weights", dict, {}))
        if Loop.PAIDLOOP.value in weights:
            adapter = Engine.paid_default_engine().value
            if adapter in weights:
                raise ConfigError(
                    "engines.weights", f"paidloop is {adapter}: give one of them a weight"
                )
            weights[adapter] = weights.pop(Loop.PAIDLOOP.value)
        for engine in weights:
            if engine not in Config.KNOWN_ENGINES:
                raise ConfigError("engines.weights", Config._unknown_engine(engine))
        local = Config._optional(table, "claudeloop_local", "engines.claudeloop_local", dict, {})
        evidence = Config._optional(table, "evidence", "engines.evidence", dict, {})
        invocation = Config._optional(table, "invocation", "engines.invocation", str, "subprocess")
        if invocation not in Config.ENGINE_INVOCATIONS:
            raise ConfigError(
                "engines.invocation",
                f"must be one of {Config.ENGINE_INVOCATIONS}, got {invocation!r}",
            )
        return EnginesConfig(
            enabled=enabled,
            weights=weights,
            claudeloop_local=ClaudeloopLocalConfig.from_table(local, "engines.claudeloop_local"),
            invocation=invocation,
            evidence=EvidenceConfig.from_table(evidence, "engines.evidence"),
        )

    @staticmethod
    def _parse_phase(table: dict[str, Any], path: str, default_effort: str) -> PhaseConfig:
        effort = Config._optional(table, "effort", f"{path}.effort", str, default_effort)
        if effort not in Config.VALID_EFFORTS:
            raise ConfigError(
                f"{path}.effort", f"must be one of {Config.VALID_EFFORTS}, got {effort!r}"
            )
        engines_raw = table.get("engines")
        engines = Engine.expand_loop_keywords(engines_raw) if engines_raw is not None else None
        # A phase's engine list is not otherwise checked against the known engines, so a
        # retired one would be dropped without a word; it is refused instead (ADR-0078).
        for engine in engines or ():
            if engine in Engine.RETIRED_ENGINES:
                raise ConfigError(f"{path}.engines", Config._unknown_engine(engine))
        parallelism = table.get("parallelism")
        return PhaseConfig(effort=effort, engines=engines, parallelism=parallelism)

    @staticmethod
    def _parse_phases(data: dict[str, Any]) -> PhasesConfig:
        table = Config._optional(data, "phases", "phases", dict, {})
        design = Config._optional(table, "design", "phases.design", dict, {})
        build = Config._optional(table, "build", "phases.build", dict, {})
        review = Config._optional(table, "review", "phases.review", dict, {})
        return PhasesConfig(
            design=Config._parse_phase(design, "phases.design", "high"),
            build=Config._parse_phase(build, "phases.build", "low"),
            review=Config._parse_phase(review, "phases.review", "high"),
        )

    @staticmethod
    def _parse_provision(data: dict[str, Any]) -> ProvisionConfig:
        table = Config._optional(data, "provision", "provision", dict, {})
        plugins = tuple(Config._optional(table, "plugins", "provision.plugins", list, []))
        return ProvisionConfig(plugins=plugins)

    @staticmethod
    def _parse_deploy(data: dict[str, Any]) -> DeployConfig:
        return DeployConfig.from_mapping(data)

    @staticmethod
    def _parse_notifications(data: dict[str, Any]) -> NotificationsConfig:
        from vibey.domain.engine.services.notifications_config import NotificationsConfig

        table = Config._optional(data, "notifications", "notifications", dict, {})
        raw_webhooks = Config._optional(table, "webhooks", "notifications.webhooks", list, [])
        webhooks: list[NotificationWebhookConfig] = []
        for index, raw_webhook in enumerate(raw_webhooks):
            path = f"notifications.webhooks[{index}]"
            if not isinstance(raw_webhook, dict):
                raise ConfigError(path, "must be a table")
            url = Config._require(raw_webhook, "url", f"{path}.url", str).strip()
            if not url:
                raise ConfigError(f"{path}.url", "must not be empty")
            secret = raw_webhook.get("secret")
            if secret is not None and not isinstance(secret, str):
                raise ConfigError(f"{path}.secret", "must be a str or omitted")
            webhooks.append(NotificationWebhookConfig(url=url, secret=secret))
        return NotificationsConfig(
            enabled=Config._optional(table, "enabled", "notifications.enabled", bool, False),
            webhooks=tuple(webhooks),
            messaging=Config._optional(table, "messaging", "notifications.messaging", bool, True),
            email_to=Config._recipients(table, "email_to"),
            sms_to=Config._recipients(table, "sms_to"),
            remind_after_seconds=Config._count(
                table,
                "remind_after_seconds",
                "notifications",
                GateNotice.DEFAULT_REMIND_AFTER_SECONDS,
            ),
            remind_every_seconds=Config._count(
                table,
                "remind_every_seconds",
                "notifications",
                GateNotice.DEFAULT_REMIND_EVERY_SECONDS,
            ),
            max_reminders=Config._count(
                table, "max_reminders", "notifications", GateNotice.DEFAULT_MAX_REMINDERS
            ),
            sweep_interval_seconds=Config._count(
                table,
                "sweep_interval_seconds",
                "notifications",
                GateNotice.DEFAULT_SWEEP_INTERVAL_SECONDS,
            ),
        )

    @staticmethod
    def _recipients(table: dict[str, Any], key: str) -> tuple[str, ...]:
        """A `[notifications]` recipient list: strings only, blanks dropped, each stripped. A
        module-level function beside the other `_parse_*` helpers it serves (see `_count`)."""
        raw = Config._optional(table, key, f"notifications.{key}", list, [])
        recipients: list[str] = []
        for index, item in enumerate(raw):
            if not isinstance(item, str):
                raise ConfigError(f"notifications.{key}[{index}]", "must be a str")
            if item.strip():
                recipients.append(item.strip())
        return tuple(recipients)

    @staticmethod
    def _count(table: dict[str, Any], key: str, section: str, default: int) -> int:
        """An integer key, refusing a bool: `true` is an int to isinstance, and a count written
        `true` is a mistake. A module-level function beside the other `_parse_*` helpers it
        serves, which are functions for the same reason: the schema's parsing is one module's
        private vocabulary, not an object anything else holds."""
        value = table.get(key, default)
        if type(value) is not int:
            raise ConfigError(f"{section}.{key}", f"must be a int, got {type(value).__name__}")
        return value

    @staticmethod
    def _parse_otlp(telemetry: dict[str, Any]) -> OtlpConfig:
        from vibey.domain.engine.models.otlp_config import OtlpConfig

        table = Config._optional(telemetry, "otlp", "telemetry.otlp", dict, {})
        unknown = set(table) - Config._OTLP_KEYS
        if unknown:
            # `headers` is the one a reader will try: say why it is not a key.
            raise ConfigError(
                f"telemetry.otlp.{sorted(unknown)[0]}",
                "is not a key; request headers come from the environment variable named by "
                "headers_env, never from the file"
                if "headers" in unknown
                else "is not a key",
            )
        endpoint = table.get("endpoint")
        if endpoint is not None and not isinstance(endpoint, str):
            raise ConfigError("telemetry.otlp.endpoint", "must be a str or omitted")
        return OtlpConfig(
            enabled=Config._optional(table, "enabled", "telemetry.otlp", bool, False),
            endpoint=endpoint,
            protocol=Config._otlp_str(table, "protocol", "http/protobuf"),
            headers_env=Config._otlp_str(table, "headers_env", Config.DEFAULT_OTLP_HEADERS_ENV),
            service_name=Config._otlp_str(table, "service_name", Config.DEFAULT_OTLP_SERVICE_NAME),
            metric_interval_seconds=Config._count(
                table,
                "metric_interval_seconds",
                "telemetry.otlp",
                Config.DEFAULT_OTLP_METRIC_INTERVAL_SECONDS,
            ),
            timeout_seconds=Config._count(
                table, "timeout_seconds", "telemetry.otlp", Config.DEFAULT_OTLP_TIMEOUT_SECONDS
            ),
        )

    @staticmethod
    def parse_otlp_config(telemetry: dict[str, Any]) -> OtlpConfig:
        """`[telemetry.otlp]` out of a `[telemetry]` table (the person's own file reads it this way,
        because a project's file is not trusted with it; see `vibey.bootstrap.engine.services.bootstrap_support`)."""
        return Config._parse_otlp(telemetry)

    _OTLP_KEYS = frozenset(
        {
            "enabled",
            "endpoint",
            "protocol",
            "headers_env",
            "service_name",
            "metric_interval_seconds",
            "timeout_seconds",
        }
    )

    @staticmethod
    def _otlp_str(table: dict[str, Any], key: str, default: str) -> str:
        value = table.get(key, default)
        if not isinstance(value, str):
            raise ConfigError(f"telemetry.otlp.{key}", f"must be a str, got {type(value).__name__}")
        return value

    @staticmethod
    def _parse_telemetry(data: dict[str, Any]) -> TelemetryConfig:
        from vibey.domain.engine.models.telemetry_config import TelemetryConfig

        table = Config._optional(data, "telemetry", "telemetry", dict, {})
        export_path = table.get("export_path")
        if export_path is not None and not isinstance(export_path, str):
            raise ConfigError("telemetry.export_path", "must be a str or omitted")
        return TelemetryConfig(
            enabled=Config._optional(table, "enabled", "telemetry.enabled", bool, True),
            export_path=export_path,
            otlp=Config._parse_otlp(table),
            max_spans=Config._count(
                table, "max_spans", "telemetry", Config.DEFAULT_TELEMETRY_MAX_SPANS
            ),
            max_samples=Config._count(
                table, "max_samples", "telemetry", Config.DEFAULT_TELEMETRY_MAX_SAMPLES
            ),
        )

    @staticmethod
    def _parse_test_harness(data: dict[str, Any]) -> TestHarnessConfig:
        """`[test_harness]`: the keys the table names, TOML arrays as tuples. Unknown keys are
        ignored, as every table's are; `TestHarnessConfig` checks each value."""
        from dataclasses import fields

        from vibey.domain.engine.services.test_harness_config import TestHarnessConfig

        table = Config._optional(data, "test_harness", "test_harness", dict, {})
        given: dict[str, Any] = {
            key.name: tuple(table[key.name])
            if isinstance(table[key.name], list)
            else table[key.name]
            for key in fields(TestHarnessConfig)
            if key.name in table
        }
        return TestHarnessConfig(**given)

    @staticmethod
    def _parse_features(data: dict[str, Any]) -> FeaturesConfig:
        from vibey.domain.engine.services.features_config import FeaturesConfig

        table = Config._optional(data, "features", "features", dict, {})
        return FeaturesConfig(
            gptossloop=Config._optional(table, "gptossloop", "features.gptossloop", bool, False),
            qwenloop=Config._optional(table, "qwenloop", "features.qwenloop", bool, False),
            claudeloop_local=Config._optional(
                table, "claudeloop_local", "features.claudeloop_local", bool, False
            ),
        )

    @staticmethod
    def _parse_qwenloop(data: dict[str, Any]) -> QwenloopConfig:
        table = Config._optional(data, "qwenloop", "qwenloop", dict, {})
        backend = Config._optional(table, "backend", "qwenloop.backend", str, "auto")
        if backend not in {"auto", "llama.cpp", "vllm"}:
            raise ConfigError("qwenloop.backend", "must be one of ('auto', 'llama.cpp', 'vllm')")
        result = QwenloopConfig(
            backend=backend,
            portable_profile=Config._optional(
                table,
                "portable_profile",
                "qwenloop.portable_profile",
                str,
                "qwen2.5-coder-14b-q5-k-m",
            ),
            nvidia_profile=Config._optional(
                table, "nvidia_profile", "qwenloop.nvidia_profile", str, "qwen2.5-coder-14b-bf16"
            ),
            idle_timeout_seconds=Config._optional(
                table, "idle_timeout_seconds", "qwenloop.idle_timeout_seconds", int, 900
            ),
            startup_timeout_seconds=Config._optional(
                table, "startup_timeout_seconds", "qwenloop.startup_timeout_seconds", int, 180
            ),
            context_window=Config._optional(
                table, "context_window", "qwenloop.context_window", int, 32_768
            ),
        )
        if result.idle_timeout_seconds < 0:
            raise ConfigError("qwenloop.idle_timeout_seconds", "must be non-negative")
        if result.startup_timeout_seconds <= 0 or result.context_window <= 0:
            raise ConfigError(
                "qwenloop", "startup_timeout_seconds and context_window must be positive"
            )
        return result

    @staticmethod
    def _parse_tracker(data: dict[str, Any]) -> TrackerConfig:
        table = Config._optional(data, "tracker", "tracker", dict, {})
        return TrackerConfig(
            url=Config._optional(table, "url", "tracker.url", str, None),
            token=Config._optional(table, "token", "tracker.token", str, None),
            workspace_slug=Config._optional(
                table, "workspace_slug", "tracker.workspace_slug", str, None
            ),
            project_id=Config._optional(table, "project_id", "tracker.project_id", str, None),
        )

    @staticmethod
    def _parse_docs(data: dict[str, Any]) -> DocsConfig:
        table = Config._optional(data, "docs", "docs", dict, {})
        book_id = table.get("book_id")
        if book_id is not None and (isinstance(book_id, bool) or not isinstance(book_id, int)):
            raise ConfigError("docs.book_id", "must be an integer or omitted")
        return DocsConfig(
            url=Config._optional(table, "url", "docs.url", str, None),
            token_id=Config._optional(table, "token_id", "docs.token_id", str, None),
            token_secret=Config._optional(table, "token_secret", "docs.token_secret", str, None),
            book_id=book_id,
        )

    @staticmethod
    def _parse_secrets(data: dict[str, Any]) -> SecretsConfig:
        table = Config._optional(data, "secrets", "secrets", dict, {})
        required = Config._optional(table, "required", "secrets.required", list, [])
        for key in required:
            if not isinstance(key, str) or not key.strip():
                raise ConfigError(
                    "secrets.required", f"every entry must be a non-empty string, got {key!r}"
                )
        return SecretsConfig(
            url=Config._optional(table, "url", "secrets.url", str, None),
            token=Config._optional(table, "token", "secrets.token", str, None),
            required=tuple(required),
        )

    @staticmethod
    def _parse_files(data: dict[str, Any]) -> FilesConfig:
        table = Config._optional(data, "files", "files", dict, {})
        return FilesConfig(
            url=Config._optional(table, "url", "files.url", str, None),
            user=Config._optional(table, "user", "files.user", str, None),
            password=Config._optional(table, "password", "files.password", str, None),
        )

    @staticmethod
    def _parse_email(data: dict[str, Any]) -> EmailConfig:
        table = Config._optional(data, "email", "email", dict, {})
        smtp_port = table.get("smtp_port")
        if smtp_port is not None and (
            isinstance(smtp_port, bool) or not isinstance(smtp_port, int)
        ):
            raise ConfigError("email.smtp_port", "must be an integer or omitted")
        return EmailConfig(
            smtp_host=Config._optional(table, "smtp_host", "email.smtp_host", str, None),
            smtp_port=smtp_port,
            username=Config._optional(table, "username", "email.username", str, None),
            password=Config._optional(table, "password", "email.password", str, None),
            from_email=Config._optional(table, "from_email", "email.from_email", str, None),
        )

    @staticmethod
    def _parse_sms(data: dict[str, Any]) -> SmsConfig:
        table = Config._optional(data, "sms", "sms", dict, {})
        return SmsConfig(
            url=Config._optional(table, "url", "sms.url", str, None),
            username=Config._optional(table, "username", "sms.username", str, None),
            password=Config._optional(table, "password", "sms.password", str, None),
            sender=Config._optional(table, "sender", "sms.sender", str, None),
        )

    @staticmethod
    def _parse_messaging(data: dict[str, Any]) -> MessagingConfig:
        table = Config._optional(data, "messaging", "messaging", dict, {})
        return MessagingConfig(
            url=Config._optional(table, "url", "messaging.url", str, None),
            token=Config._optional(table, "token", "messaging.token", str, None),
            room_id=Config._optional(table, "room_id", "messaging.room_id", str, None),
        )

    @staticmethod
    def _parse_config_store(data: dict[str, Any]) -> ConfigStoreConfig:
        table = Config._optional(data, "config_store", "config_store", dict, {})
        return ConfigStoreConfig(
            url=Config._optional(table, "url", "config_store.url", str, None),
            token=Config._optional(table, "token", "config_store.token", str, None),
            project_id=Config._optional(table, "project_id", "config_store.project_id", str, None),
            environment=Config._optional(
                table, "environment", "config_store.environment", str, "dev"
            ),
        )

    @staticmethod
    def _parse_cache(data: dict[str, Any]) -> CacheConfig:
        table = Config._optional(data, "cache", "cache", dict, {})
        return CacheConfig(
            url=Config._optional(table, "url", "cache.url", str, None),
        )

    @staticmethod
    def _parse_bus(data: dict[str, Any]) -> BusConfig:
        table = Config._optional(data, "bus", "bus", dict, {})
        mode = Config._optional(table, "mode", "bus.mode", str, "auto")
        if mode not in {"auto", "singleton", "multiplexer", "hybrid"}:
            raise ConfigError("bus.mode", "must be 'auto', 'singleton', 'multiplexer', or 'hybrid'")
        concurrency = Config._optional(
            table, "hybrid_concurrency", "bus.hybrid_concurrency", int, 4
        )
        if isinstance(concurrency, bool) or concurrency <= 0:
            raise ConfigError("bus.hybrid_concurrency", "must be a positive integer")
        prefix = Config._optional(table, "prefix", "bus.prefix", str, "vibey")
        if Config._BUS_PREFIX.fullmatch(prefix) is None:
            raise ConfigError(
                "bus.prefix", "must start with a lowercase letter, then at most 31 of a-z 0-9 _ -"
            )
        return BusConfig(
            amqp_url=Config._optional(table, "amqp_url", "bus.amqp_url", str, None),
            prefix=prefix,
            url=Config._optional(table, "url", "bus.url", str, None),
            username=Config._optional(table, "username", "bus.username", str, None),
            password=Config._optional(table, "password", "bus.password", str, None),
            vhost=Config._optional(table, "vhost", "bus.vhost", str, "/"),
            mode=mode,
            hybrid_concurrency=concurrency,
        )

    @staticmethod
    def _parse_blob(data: dict[str, Any]) -> BlobConfig:
        table = Config._optional(data, "blob", "blob", dict, {})
        return BlobConfig(
            url=Config._optional(table, "url", "blob.url", str, None),
            access_key=Config._optional(table, "access_key", "blob.access_key", str, None),
            secret_key=Config._optional(table, "secret_key", "blob.secret_key", str, None),
            region=Config._optional(table, "region", "blob.region", str, "us-east-1"),
        )

    @staticmethod
    def _parse_siem(data: dict[str, Any]) -> SiemConfig:
        table = Config._optional(data, "siem", "siem", dict, {})
        return SiemConfig(
            url=Config._optional(table, "url", "siem.url", str, None),
            username=Config._optional(table, "username", "siem.username", str, None),
            password=Config._optional(table, "password", "siem.password", str, None),
            index=Config._optional(table, "index", "siem.index", str, "vibey-audit"),
        )

    @staticmethod
    def parse_config(data: dict[str, Any]) -> VibeyConfig:
        """Validate an already-parsed TOML dict and build a VibeyConfig.

        Raises ConfigError on the first violation found.
        """
        from vibey.domain.engine.models.build_config import BuildConfig
        from vibey.domain.engine.models.design_config import DesignConfig
        from vibey.domain.engine.models.queue_config import QueueConfig
        from vibey.domain.engine.models.vibey_config import VibeyConfig
        from vibey.domain.engine.models.visual_config import VisualConfig
        from vibey.domain.engine.services.engine_dispatch_config import EngineDispatchConfig
        from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy
        from vibey.domain.engine.services.loop_services_config_parser import (
            LoopServicesConfigParser,
        )
        from vibey.domain.engine.services.measure_config import MeasureConfig
        from vibey.domain.engine.services.media_config import MediaConfig
        from vibey.domain.engine.services.publish_config import PublishConfig
        from vibey.domain.engine.services.surfaces_config_parser import SurfacesConfigParser

        features = Config._parse_features(data)
        engines = Config._parse_engines(data, features)
        phase_engines = (
            *(
                Config._optional(
                    Config._optional(data, "phases", "phases", dict, {}),
                    "design",
                    "phases.design",
                    dict,
                    {},
                ).get("engines")
                or []
            ),
            *(
                Config._optional(
                    Config._optional(data, "phases", "phases", dict, {}),
                    "build",
                    "phases.build",
                    dict,
                    {},
                ).get("engines")
                or []
            ),
            *(
                Config._optional(
                    Config._optional(data, "phases", "phases", dict, {}),
                    "review",
                    "phases.review",
                    dict,
                    {},
                ).get("engines")
                or []
            ),
        )
        for engine, key in Config.LOCAL_ENGINE_FEATURES.items():
            if not features.enables(engine) and (
                engine in engines.enabled or engine in phase_engines
            ):
                hint = Config._SWITCH_HINTS.get(engine, "")
                raise ConfigError(
                    f"features.{key}", f"must be true before {engine} can be requested{hint}"
                )
        if "enabled" not in Config._optional(data, "engines", "engines", dict, {}):
            # An omitted pool is the default pool plus every local engine switched on.
            switched_on = tuple(e for e in Config.LOCAL_ENGINE_FEATURES if features.enables(e))
            unique_enabled: list[str] = []
            for e in (*engines.enabled, *switched_on):
                if e not in unique_enabled:
                    unique_enabled.append(e)
            engines = replace(engines, enabled=tuple(unique_enabled))
        return VibeyConfig(
            project=Config._parse_project(data),
            isolation=Config._parse_isolation(data),
            budget=Config._parse_budget(data),
            engines=engines,
            phases=Config._parse_phases(data),
            provision=Config._parse_provision(data),
            deploy=Config._parse_deploy(data),
            notifications=Config._parse_notifications(data),
            telemetry=Config._parse_telemetry(data),
            features=features,
            qwenloop=Config._parse_qwenloop(data),
            ledger=LedgerRotationPolicy.from_config(data),
            tracker=Config._parse_tracker(data),
            docs=Config._parse_docs(data),
            secrets=Config._parse_secrets(data),
            files=Config._parse_files(data),
            email=Config._parse_email(data),
            sms=Config._parse_sms(data),
            messaging=Config._parse_messaging(data),
            config_store=Config._parse_config_store(data),
            cache=Config._parse_cache(data),
            bus=Config._parse_bus(data),
            blob=Config._parse_blob(data),
            siem=Config._parse_siem(data),
            surfaces=SurfacesConfigParser().parse(
                Config._optional(data, "surfaces", "surfaces", dict, {}), "surfaces"
            ),
            queue=QueueConfig.from_data(data),
            design=DesignConfig.from_data(data),
            build=BuildConfig.from_data(data),
            engine_dispatch=EngineDispatchConfig.from_data(data),
            publish=PublishConfig.from_data(data),
            measure=MeasureConfig.from_data(data),
            media=MediaConfig.from_data(data),
            visual=VisualConfig.from_data(data),
            loop_services=LoopServicesConfigParser().parse(data),
            test_harness=Config._parse_test_harness(data),
        )

    @staticmethod
    def load_config_from_string(text: str) -> VibeyConfig:
        return Config.parse_config(Config.parse_toml_string(text))
