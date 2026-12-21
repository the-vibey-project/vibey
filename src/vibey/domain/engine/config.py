# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Parsing and validation of the vibey.toml schema.

Pure: this module accepts already-loaded TOML text or a dict and returns
either a validated ``VibeyConfig`` or a list of ``ConfigError``s. It never
touches the filesystem — reading the file is an infrastructure concern.
"""

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any, ClassVar
from urllib.parse import urlsplit

from vibey.domain.engine.defect import DEFAULT_IDENTICAL_FAILURES, MIN_IDENTICAL_FAILURES
from vibey.domain.engine.design_default_scope import DEFAULT_SCOPE, DefaultScope
from vibey.domain.engine.egress import EgressPolicy, EgressRuleError
from vibey.domain.engine.engine import RETIRED_ENGINES
from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.gate_notice import (
    DEFAULT_MAX_REMINDERS,
    DEFAULT_REMIND_AFTER_SECONDS,
    DEFAULT_REMIND_EVERY_SECONDS,
    DEFAULT_SWEEP_INTERVAL_SECONDS,
    ReminderSchedule,
)
from vibey.domain.engine.image_reference import ImageReference
from vibey.domain.engine.queue_priority import OPERATOR_SOURCE
from vibey.domain.engine.queue_reap import (
    DEFAULT_DEAD_LETTER_MIN_DEPTH,
    DEFAULT_LEASE_GRACE_SECONDS,
    DEFAULT_STALE_READY_SECONDS,
    BrokerPolicy,
    ReapThresholds,
)
from vibey.domain.engine.research_gap import (
    DEFAULT_RESEARCH_ON_UNAVAILABLE,
    ResearchOnUnavailable,
)
from vibey.domain.engine.slicing import DEFAULT_MAX_CHILDREN
from vibey.domain.engine.vm_template import VmTemplateReference

VALID_ISOLATION_LEVELS = ("worktree", "container", "vm")
VALID_EFFORTS = ("trivial", "low", "standard", "high", "max")
# The default engine pool when `[engines] enabled` is not declared: the Claude Code CLI
# (claudeloop, a paid engine). The local runners are opt-in; see LOCAL_ENGINES_ON_BY_DEFAULT.
DEFAULT_ENGINES = ("claudeloop",)
# Local engines, each behind its own `[features]` switch (ADR-0015, ADR-0038). The
# feature key is the engine id with the hyphen a TOML bare key cannot carry.
LOCAL_ENGINE_FEATURES = {
    "gptossloop": "gptossloop",
    "qwenloop": "qwenloop",
    "claudeloop-local": "claudeloop_local",
}
# The local engines whose switch is on when nothing sets it. Empty: every local engine
# (gptossloop, qwenloop, claudeloop-local) is switched on by declaration only, so the
# Claude Code CLI is the default engine. Each switch still reads its env var or `[features]` key.
LOCAL_ENGINES_ON_BY_DEFAULT: frozenset[str] = frozenset()
KNOWN_ENGINES = (
    "claudeloop",
    "codexloop",
    "gptossloop",
    "qwenloop",
    "claudeloop-local",
)
# Said beside a refused request for an engine whose meaning changed, so the operator who
# configured the old one learns what it became (ADR-0064).
_SWITCH_HINTS = {
    "qwenloop": (
        " -- qwenloop runs a Qwen model since ADR-0064; the gpt-oss engine it used to be is "
        "gptossloop, switched on by its own feature"
    ),
}
DEFAULT_CLAUDELOOP_LOCAL_PROFILE = "local"
DEFAULT_LOCAL_CONTEXT_WINDOW = 32_768
# The bound, in seconds, on each blocking network operation of a sovereign surface adapter
# (doctrine 10), so a server that accepts the connection and never answers cannot block its caller
# for ever. `[surfaces] adapter_timeout_seconds` or VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS
# overrides it (doctrine 12.c).
DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS = 10
# The newest-N caps on the in-process telemetry buffers: finished spans, and the latency and
# duration samples kept per series. `[telemetry] max_spans` / `max_samples` override them.
DEFAULT_TELEMETRY_MAX_SPANS = 10_000
DEFAULT_TELEMETRY_MAX_SAMPLES = 1_000
SURFACE_ADAPTER_TIMEOUT_BOUNDS = (1, 600)
# `[telemetry.otlp]`: the OTLP exporter's defaults, and the wire protocols it can speak.
OTLP_PROTOCOLS = ("http/protobuf", "grpc")
DEFAULT_OTLP_HEADERS_ENV = "OTEL_EXPORTER_OTLP_HEADERS"
DEFAULT_OTLP_SERVICE_NAME = "vibey"
DEFAULT_OTLP_METRIC_INTERVAL_SECONDS = 60
DEFAULT_OTLP_TIMEOUT_SECONDS = 10


class ConfigError(VibeyError):
    """Raised when vibey.toml fails validation."""

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


@dataclass(frozen=True, slots=True)
class ProjectConfig:
    name: str
    repo: str = "."
    max_cycles: int = 10
    strict_loopback: bool = False


@dataclass(frozen=True, slots=True)
class IsolationConfig:
    level: str = "worktree"
    allow_push: bool = False
    egress: tuple[str, ...] = ()
    image: str = ""
    gate_image: str = ""
    vm_template: str = ""
    """The Lima template (a built-in name or a local YAML path) a `vm` job's VM boots from."""
    vm_cpus: int = 2
    vm_memory_gib: int = 4
    vm_disk_gib: int = 20
    vm_limactl: str = "limactl"
    """The Lima command line (a name on PATH or an absolute path). Declared, never searched for."""


@dataclass(frozen=True, slots=True)
class BudgetConfig:
    max_dollars_per_cycle: float | None = None
    max_dollars_total: float | None = None
    max_turns_per_item: int | None = None


@dataclass(frozen=True, slots=True)
class ClaudeloopLocalConfig:
    """`[engines.claudeloop_local]`: which claudeloop backend profile the
    claudeloop-local engine runs, and what vibey may claim about it (ADR-0038).

    - ``profile`` names a `[profiles.NAME]` table in claudeloop's own config; the
      profile, not vibey, carries the local server's ``base_url`` and the model tiers.
    - ``context_window`` is the descriptor's context window; keep it equal to the
      profile's own ``context_window`` and the server's ``OLLAMA_CONTEXT_LENGTH``.
    - ``structured_verdict`` claims the capability. Off by default: a local model
      earns it only when ``vibey doctor --conformance`` proves it for the model the
      profile configures, and a claim conformance cannot prove makes the engine
      ineligible rather than trusted.
    """

    profile: str = DEFAULT_CLAUDELOOP_LOCAL_PROFILE
    context_window: int = DEFAULT_LOCAL_CONTEXT_WINDOW
    structured_verdict: bool = False

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "ClaudeloopLocalConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        profile = _optional(
            table, "profile", f"{path}.profile", str, DEFAULT_CLAUDELOOP_LOCAL_PROFILE
        )
        if not profile.strip():
            raise ConfigError(f"{path}.profile", "must name a claudeloop backend profile")
        context_window = _optional(
            table, "context_window", f"{path}.context_window", int, DEFAULT_LOCAL_CONTEXT_WINDOW
        )
        if isinstance(context_window, bool) or context_window <= 0:
            raise ConfigError(f"{path}.context_window", "must be a positive integer")
        return cls(
            profile=profile.strip(),
            context_window=context_window,
            structured_verdict=_optional(
                table, "structured_verdict", f"{path}.structured_verdict", bool, False
            ),
        )


@dataclass(frozen=True, slots=True)
class EnginesConfig:
    enabled: tuple[str, ...] = DEFAULT_ENGINES
    weights: dict[str, int] = field(default_factory=dict)
    claudeloop_local: ClaudeloopLocalConfig = field(default_factory=ClaudeloopLocalConfig)
    invocation: str = "subprocess"
    """How vibey invokes a loop engine: `subprocess` (today) or `service` (ADR-0044 §14)."""


@dataclass(frozen=True, slots=True)
class PhaseConfig:
    effort: str = "standard"
    engines: tuple[str, ...] | None = None
    parallelism: int | None = None


@dataclass(frozen=True, slots=True)
class PhasesConfig:
    design: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="high"))
    build: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="low"))
    review: PhaseConfig = field(default_factory=lambda: PhaseConfig(effort="high"))


@dataclass(frozen=True, slots=True)
class ProvisionConfig:
    plugins: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DeployConfig:
    enabled: bool = False
    target: str = "openstack"
    iac: str = "bicep"


@dataclass(frozen=True, slots=True)
class NotificationWebhookConfig:
    """One signed outbound notification destination."""

    url: str
    secret: str | None = None


@dataclass(frozen=True, slots=True)
class NotificationsConfig:
    """Operator notifications for a project.

    Notifications stay opt-in because outbound webhooks, messages, email and SMS are
    side effects, and no channel reaches a person with zero configuration. Once
    enabled, messaging defaults on (it still needs a room on the host) and webhook,
    email and SMS destinations are explicit. There is no OS desktop channel: it was
    retired when ACP became the primary interface, so gates and phase changes
    surface in the chat and in `vibey gates`. A `desktop` key left in an older
    `vibey.toml` is read and ignored, never an error (ADR-0101).

    Whether a gate's notices reached anyone is recorded either way (`GateNotified`
    / `GateNoticeUndeliverable`), and `vibey doctor` counts the gates nobody will
    be told about. A gate still open `remind_after_seconds` after it was raised is
    reminded about every `remind_every_seconds`, at most `max_reminders` times (0:
    never); an idle worker looks for due reminders every `sweep_interval_seconds`.
    """

    enabled: bool = False
    webhooks: tuple[NotificationWebhookConfig, ...] = ()
    messaging: bool = True
    email_to: tuple[str, ...] = ()
    sms_to: tuple[str, ...] = ()
    remind_after_seconds: int = DEFAULT_REMIND_AFTER_SECONDS
    remind_every_seconds: int = DEFAULT_REMIND_EVERY_SECONDS
    max_reminders: int = DEFAULT_MAX_REMINDERS
    sweep_interval_seconds: int = DEFAULT_SWEEP_INTERVAL_SECONDS

    def __post_init__(self) -> None:
        for name in ("remind_after_seconds", "remind_every_seconds", "sweep_interval_seconds"):
            if getattr(self, name) < 1:
                raise ConfigError(f"notifications.{name}", "must be at least 1")
        if self.max_reminders < 0:
            raise ConfigError("notifications.max_reminders", "must not be negative")

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "NotificationsConfig":
        """Read `[notifications]` from a whole parsed document -- a vibey.toml, or the
        configuration a project was stored with. Needs nothing else in it."""
        return _parse_notifications(dict(data))

    def reminders(self) -> ReminderSchedule:
        return ReminderSchedule(
            after_seconds=self.remind_after_seconds,
            every_seconds=self.remind_every_seconds,
            max_reminders=self.max_reminders,
        )


@dataclass(frozen=True, slots=True)
class OtlpConfig:
    """`[telemetry.otlp]`: the OpenTelemetry (OTLP) exporter, off unless `enabled`.

    No key holds a secret. Request headers (usually a bearer token) are read from the
    environment variable named by `headers_env`, as `k=v,k2=v2`; the file only ever names
    that variable. The endpoint may not carry userinfo for the same reason.
    """

    enabled: bool = False
    # None leaves the endpoint to the SDK's own rules (`OTEL_EXPORTER_OTLP_ENDPOINT`, else
    # the protocol's localhost default).
    endpoint: str | None = None
    protocol: str = "http/protobuf"
    headers_env: str = DEFAULT_OTLP_HEADERS_ENV
    service_name: str = DEFAULT_OTLP_SERVICE_NAME
    metric_interval_seconds: int = DEFAULT_OTLP_METRIC_INTERVAL_SECONDS
    timeout_seconds: int = DEFAULT_OTLP_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        if self.protocol not in OTLP_PROTOCOLS:
            raise ConfigError(
                "telemetry.otlp.protocol", f"must be one of {', '.join(OTLP_PROTOCOLS)}"
            )
        if self.endpoint is not None:
            parsed = urlsplit(self.endpoint)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ConfigError("telemetry.otlp.endpoint", "must be an http(s) URL")
            if parsed.username is not None or parsed.password is not None:
                raise ConfigError(
                    "telemetry.otlp.endpoint",
                    "must not carry credentials; put request headers in the environment "
                    "variable named by headers_env",
                )
        # Only an OpenTelemetry headers variable may be named: the file chooses where the
        # headers go, so it must not also be able to choose any secret in the environment to
        # send there (`GITHUB_TOKEN`, a DSN).
        if not re.fullmatch(r"OTEL_[A-Z0-9_]*HEADERS", self.headers_env):
            raise ConfigError(
                "telemetry.otlp.headers_env",
                "must be an OpenTelemetry headers variable, such as OTEL_EXPORTER_OTLP_HEADERS",
            )
        if not self.service_name.strip():
            raise ConfigError("telemetry.otlp.service_name", "must not be empty")
        for name in ("metric_interval_seconds", "timeout_seconds"):
            if getattr(self, name) < 1:
                raise ConfigError(f"telemetry.otlp.{name}", "must be at least 1")


@dataclass(frozen=True, slots=True)
class TelemetryConfig:
    """Whether in-process spans and production rotation metrics are recorded, and whether
    they are also exported over OTLP (`otlp`, off by default)."""

    enabled: bool = True
    export_path: str | None = None
    otlp: OtlpConfig = field(default_factory=OtlpConfig)
    # Newest-N caps on the in-process buffers, so a long-running worker cannot grow them
    # without bound. Both must be at least 1.
    max_spans: int = DEFAULT_TELEMETRY_MAX_SPANS
    max_samples: int = DEFAULT_TELEMETRY_MAX_SAMPLES

    def __post_init__(self) -> None:
        for name in ("max_spans", "max_samples"):
            if getattr(self, name) < 1:
                raise ConfigError(f"telemetry.{name}", "must be at least 1")


@dataclass(frozen=True, slots=True)
class FeaturesConfig:
    # Off unless declared: the sovereign local runner on GPT-OSS (ADR-0064).
    gptossloop: bool = False
    # The same runner on a Qwen model; opt-in.
    qwenloop: bool = False
    claudeloop_local: bool = False

    def enables(self, engine: str) -> bool:
        """Whether the switch for a local engine id is on; paid engines need none."""
        key = LOCAL_ENGINE_FEATURES.get(engine)
        return key is None or bool(getattr(self, key))


@dataclass(frozen=True, slots=True)
class QwenloopConfig:
    backend: str = "auto"
    portable_profile: str = "qwen2.5-coder-14b-q5-k-m"
    nvidia_profile: str = "qwen2.5-coder-14b-bf16"
    idle_timeout_seconds: int = 900
    startup_timeout_seconds: int = 180
    context_window: int = 32_768


# The operational surfaces of ADR-0042. Each table is optional: an omitted
# table (or an omitted key) leaves the surface on its in-memory default, so a
# project runs with no external service configured at all. A real endpoint is
# how an operator declares a self-hosted sovereign service (or a paid relay).


@dataclass(frozen=True, slots=True)
class TrackerConfig:
    """`[tracker]`: the Issue Tracker surface (sovereign default: Plane).

    Plane's work-item routes are workspace-scoped
    (`/api/v1/workspaces/{workspace_slug}/projects/{project_id}/work-items/`),
    so both identifiers are required to address a project.
    """

    url: str | None = None
    token: str | None = None
    workspace_slug: str | None = None
    project_id: str | None = None


@dataclass(frozen=True, slots=True)
class DocsConfig:
    """`[docs]`: the Documentation surface (sovereign default: BookStack)."""

    url: str | None = None
    token_id: str | None = None
    token_secret: str | None = None
    book_id: int | None = None


@dataclass(frozen=True, slots=True)
class SecretsConfig:
    """`[secrets]`: the Secrets surface (sovereign default: OpenBao)."""

    url: str | None = None
    token: str | None = None


@dataclass(frozen=True, slots=True)
class FilesConfig:
    """`[files]`: the File storage surface (sovereign default: Nextcloud)."""

    url: str | None = None
    user: str | None = None
    password: str | None = None


@dataclass(frozen=True, slots=True)
class EmailConfig:
    """`[email]`: the Email surface (sovereign default: Forward Email)."""

    smtp_host: str | None = None
    smtp_port: int | None = None
    username: str | None = None
    password: str | None = None
    from_email: str | None = None


@dataclass(frozen=True, slots=True)
class SmsConfig:
    """`[sms]`: the SMS surface (gateway: Kannel; handsets: Fossify Messages)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    sender: str | None = None


@dataclass(frozen=True, slots=True)
class MessagingConfig:
    """`[messaging]`: the Messaging surface (sovereign default: Matrix)."""

    url: str | None = None
    token: str | None = None
    room_id: str | None = None


@dataclass(frozen=True, slots=True)
class ConfigStoreConfig:
    """`[config_store]`: application configuration storage (default: Infisical)."""

    url: str | None = None
    token: str | None = None
    project_id: str | None = None
    environment: str = "dev"


@dataclass(frozen=True, slots=True)
class CacheConfig:
    """`[cache]`: the Cache surface (sovereign default: Redis)."""

    url: str | None = None


@dataclass(frozen=True, slots=True)
class BusConfig:
    """`[bus]`: the service-bus surface (sovereign default: RabbitMQ)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    vhost: str = "/"
    mode: str = "auto"
    hybrid_concurrency: int = 4
    """The vhost vibey's queues, and the reaper's reads, are scoped to (ADR-0056)."""
    amqp_url: str | None = None
    """The AMQP endpoint, as distinct from `url` (the management HTTP API). Empty means the
    in-cluster RabbitMQ (ADR-0044 §1)."""
    prefix: str = "vibey"
    """Prefixes every exchange and queue vibey declares, so they stay apart from another
    application's (Plane's Celery) on a shared broker (12.c, ADR-0044 §7)."""


@dataclass(frozen=True, slots=True)
class BlobConfig:
    """`[blob]`: the Blob storage surface (sovereign default: Garage, S3 API)."""

    url: str | None = None
    access_key: str | None = None
    secret_key: str | None = None
    region: str = "us-east-1"


@dataclass(frozen=True, slots=True)
class SiemConfig:
    """`[siem]`: the SIEM surface (sovereign default: Wazuh indexer)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    index: str = "vibey-audit"


@dataclass(frozen=True, slots=True)
class SurfacesConfig:
    """`[surfaces]`: settings every sovereign surface adapter shares."""

    adapter_timeout_seconds: int = DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "SurfacesConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        low, high = SURFACE_ADAPTER_TIMEOUT_BOUNDS
        timeout = table.get("adapter_timeout_seconds", DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not low <= timeout <= high:
            raise ConfigError(
                f"{path}.adapter_timeout_seconds", f"must be an integer from {low} to {high}"
            )
        return cls(adapter_timeout_seconds=timeout)


@dataclass(frozen=True, slots=True)
class QueuePriorityConfig:
    """`[queue.priority]`: who besides the operator may move a job ahead (ADR-0054).

    ``sources`` names the automations the operator admits, each exactly as it will
    identify itself. Empty -- the default -- admits nobody but the operator: the
    absence of a grant is refusal (12.f, 12.j), and a source that relays another
    person's words (a label anyone may set, an issue comment) is a stranger however
    it is named. ``operator`` is reserved and never declared.
    """

    sources: tuple[str, ...] = ()

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueuePriorityConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        raw = _optional(table, "sources", f"{path}.sources", list, [])
        sources: list[str] = []
        for index, value in enumerate(raw):
            where = f"{path}.sources[{index}]"
            if not isinstance(value, str):
                raise ConfigError(where, "must be a string naming a declared source")
            name = value.strip()
            if not name:
                raise ConfigError(where, "must name a source, not be blank")
            if name == OPERATOR_SOURCE:
                raise ConfigError(
                    where,
                    f"{OPERATOR_SOURCE!r} is reserved: the operator is always admitted "
                    "and is never declared",
                )
            if name in sources:
                raise ConfigError(where, f"{name!r} is declared twice")
            sources.append(name)
        return cls(sources=tuple(sources))


@dataclass(frozen=True, slots=True)
class QueueReapConfig:
    """`[queue.reap]`: when queued or held work counts as stuck, and what bounds it
    (ADR-0056). Every threshold is a key (12.c); the defaults are measured choices, each
    explained in docs/reference/configuration.md.

    The same thresholds judge the PostgreSQL job queue and every queue on the broker, so
    both reap identically. The broker keys (`owned_queue_pattern`, `consumer_timeout_seconds`,
    `delivery_limit`, ...) become the policy vibey reconciles onto the queues it owns.
    """

    enabled: bool = True
    interval_seconds: int = 60
    lease_grace_seconds: int = DEFAULT_LEASE_GRACE_SECONDS
    stale_ready_seconds: int = DEFAULT_STALE_READY_SECONDS
    dead_letter_min_depth: int = DEFAULT_DEAD_LETTER_MIN_DEPTH
    dead_letter_peek_limit: int = 100
    owned_queue_pattern: str = r"^vibey\."
    dead_letter_queue_pattern: str = r"(\.dlq|\.dead)$"
    policy_name: str = "vibey-reap"
    policy_priority: int = 0
    consumer_timeout_seconds: int = 21600
    """Six hours: at least the longest job lease (two hours for BUILD) with room, the
    ADR-0044 default. Applies to vibey's own queues only; the broker-wide default is the
    chart's `surfaces.rabbitmq.consumerTimeoutMs`."""
    delivery_limit: int = 20

    _POSITIVE: ClassVar[tuple[str, ...]] = (
        "interval_seconds",
        "stale_ready_seconds",
        "dead_letter_min_depth",
        "dead_letter_peek_limit",
        "consumer_timeout_seconds",
        "delivery_limit",
    )

    MAX_LEASE_GRACE_SECONDS: ClassVar[int] = 86_400
    """A day. A grace longer than that leaves a dead worker's job held for longer than any
    lease vibey writes is meant to last, which is no longer a grace."""

    MAX_DEAD_LETTER_PEEK_LIMIT: ClassVar[int] = 1_000
    """One management-API read returns every message it asks for in one response."""

    MIN_CONSUMER_TIMEOUT_SECONDS: ClassVar[int] = 7_200
    """The longest job lease vibey writes (BUILD, two hours). Below it, the broker would
    close the channel of a healthy consumer still inside its lease."""

    def __post_init__(self) -> None:
        for name in self._POSITIVE:
            if getattr(self, name) < 1:
                raise ConfigError(f"queue.reap.{name}", "must be at least 1")
        if not 0 <= self.lease_grace_seconds <= self.MAX_LEASE_GRACE_SECONDS:
            raise ConfigError(
                "queue.reap.lease_grace_seconds",
                f"must be from 0 to {self.MAX_LEASE_GRACE_SECONDS}",
            )
        if self.dead_letter_peek_limit > self.MAX_DEAD_LETTER_PEEK_LIMIT:
            raise ConfigError(
                "queue.reap.dead_letter_peek_limit",
                f"must be at most {self.MAX_DEAD_LETTER_PEEK_LIMIT}",
            )
        if self.consumer_timeout_seconds < self.MIN_CONSUMER_TIMEOUT_SECONDS:
            raise ConfigError(
                "queue.reap.consumer_timeout_seconds",
                f"must be at least {self.MIN_CONSUMER_TIMEOUT_SECONDS}, the longest job lease",
            )
        if self.policy_priority < 0:
            raise ConfigError("queue.reap.policy_priority", "must not be negative")
        try:
            self.broker_policy()
        except ValueError as exc:
            raise ConfigError("queue.reap", str(exc)) from exc

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueReapConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        values: dict[str, Any] = {}
        for key in cls.__dataclass_fields__:
            if key not in table:
                continue
            default = getattr(cls(), key)
            value = table[key]
            # bool is an int to isinstance; a threshold written `true` is a mistake.
            if type(value) is not type(default):
                raise ConfigError(
                    f"{path}.{key}",
                    f"must be a {type(default).__name__}, got {type(value).__name__}",
                )
            values[key] = value
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.reap] key")
        return cls(**values)

    def thresholds(self) -> ReapThresholds:
        return ReapThresholds(
            lease_grace_seconds=self.lease_grace_seconds,
            stale_ready_seconds=self.stale_ready_seconds,
            dead_letter_min_depth=self.dead_letter_min_depth,
        )

    def broker_policy(self) -> BrokerPolicy:
        return BrokerPolicy(
            name=self.policy_name,
            pattern=self.owned_queue_pattern,
            consumer_timeout_ms=self.consumer_timeout_seconds * 1000,
            delivery_limit=self.delivery_limit,
            priority=self.policy_priority,
            dead_letter_pattern=self.dead_letter_queue_pattern,
        )


@dataclass(frozen=True, slots=True)
class QueueDefectConfig:
    """`[queue.defect]`: when an exhausted job is a defect rather than bad luck.

    When a job's last `identical_failures` failures share one signature (domain/defect.py),
    the worker raises a `defect` gate that offers no more attempts, instead of a grant.
    0 switches the check off; 1 would call every single failure a defect, so it is refused.
    """

    identical_failures: int = DEFAULT_IDENTICAL_FAILURES

    def __post_init__(self) -> None:
        if self.identical_failures != 0 and self.identical_failures < MIN_IDENTICAL_FAILURES:
            raise ConfigError(
                "queue.defect.identical_failures",
                f"must be 0 (off) or at least {MIN_IDENTICAL_FAILURES}",
            )

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueDefectConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.defect] key")
        value = table.get("identical_failures", DEFAULT_IDENTICAL_FAILURES)
        # bool is an int to isinstance; a count written `true` is a mistake.
        if type(value) is not int:
            raise ConfigError(
                f"{path}.identical_failures", f"must be a int, got {type(value).__name__}"
            )
        return cls(identical_failures=value)


QUEUE_BACKENDS: tuple[str, ...] = ("postgres", "rabbitmq")
ENGINE_INVOCATIONS: tuple[str, ...] = ("subprocess", "service")
_BUS_PREFIX = re.compile(r"[a-z][a-z0-9_-]{0,31}")


@dataclass(frozen=True, slots=True)
class QueueRabbitMqConfig:
    """`[queue.rabbitmq]`: how the RabbitMQ job queue paces itself (ADR-0044).

    Declared and validated only; nothing reads it until the RabbitMQ backend lands. Every
    number a downstream lane would otherwise hard-code is a key (12.c).
    """

    delivery_limit: int = 20
    consumer_timeout_seconds: int = 21600
    wait_tiers_seconds: tuple[int, ...] = (1, 5, 30, 120, 600, 3600)
    reconcile_interval_seconds: int = 30
    """0 means every call."""
    redispatch_after_seconds: int = 900
    first_claim_wait_seconds: float = 2.0
    relay_reclaim_seconds: int = 60
    """A relay's `sending` row older than this is reclaimed."""
    relay_batch: int = 100
    """Rows one relay drain publishes."""
    relay_flush_batch: int = 20
    """Rows the after-commit fast path publishes."""
    sweep_batch: int = 500
    """Rows one lost-dispatch sweep examines."""
    dead_drain_batch: int = 100
    """Dead pointers one reconcile parks."""

    # name -> (lowest allowed, highest allowed or None for no ceiling)
    _BOUNDS: ClassVar[dict[str, tuple[float, float | None]]] = {
        "delivery_limit": (1, 1000),
        "consumer_timeout_seconds": (60, None),
        "reconcile_interval_seconds": (0, None),
        "redispatch_after_seconds": (60, None),
        "first_claim_wait_seconds": (0, None),
        "relay_reclaim_seconds": (1, None),
        "relay_batch": (1, 10_000),
        "relay_flush_batch": (1, 10_000),
        "sweep_batch": (1, 100_000),
        "dead_drain_batch": (1, 10_000),
    }

    def __post_init__(self) -> None:
        for name, (low, high) in self._BOUNDS.items():
            value = getattr(self, name)
            if value < low or (high is not None and value > high):
                span = f"at least {low}" if high is None else f"from {low} to {high}"
                raise ConfigError(f"queue.rabbitmq.{name}", f"must be {span}")
        path = "queue.rabbitmq.wait_tiers_seconds"
        tiers = self.wait_tiers_seconds
        if not tiers:
            raise ConfigError(path, "must not be empty")
        if any(tier < 1 for tier in tiers):
            raise ConfigError(path, "every tier must be at least 1 second")
        if any(later <= earlier for earlier, later in zip(tiers, tiers[1:], strict=False)):
            raise ConfigError(path, "must be strictly ascending")

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "QueueRabbitMqConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [queue.rabbitmq] key")
        values: dict[str, Any] = {}
        for key, value in table.items():
            where = f"{path}.{key}"
            if key == "wait_tiers_seconds":
                # bool is an int to isinstance; a tier written `true` is a mistake.
                if not isinstance(value, list) or any(type(tier) is not int for tier in value):
                    raise ConfigError(where, "must be a list of integers")
                values[key] = tuple(value)
            elif key == "first_claim_wait_seconds":
                if type(value) not in (int, float):
                    raise ConfigError(where, f"must be a number, got {type(value).__name__}")
                values[key] = float(value)
            else:
                if type(value) is not int:
                    raise ConfigError(where, f"must be a int, got {type(value).__name__}")
                values[key] = value
        return cls(**values)


@dataclass(frozen=True, slots=True)
class QueueConfig:
    """`[queue]`: the job queue's declared policy."""

    priority: QueuePriorityConfig = field(default_factory=QueuePriorityConfig)
    reap: QueueReapConfig = field(default_factory=QueueReapConfig)
    defect: QueueDefectConfig = field(default_factory=QueueDefectConfig)
    backend: str = "postgres"
    """`postgres` (today) or `rabbitmq`; read by the queue port's selection (ADR-0044 §1)."""
    rabbitmq: QueueRabbitMqConfig = field(default_factory=QueueRabbitMqConfig)

    def __post_init__(self) -> None:
        if self.backend not in QUEUE_BACKENDS:
            raise ConfigError(
                "queue.backend", f"must be one of {QUEUE_BACKENDS}, got {self.backend!r}"
            )

    @classmethod
    def from_data(cls, data: dict[str, Any]) -> "QueueConfig":
        """Read `[queue]` from a whole parsed document. Needs nothing else in it, so a
        reader that wants only the queue policy does not demand `[project]`."""
        table = _optional(data, "queue", "queue", dict, {})
        priority = _optional(table, "priority", "queue.priority", dict, {})
        reap = _optional(table, "reap", "queue.reap", dict, {})
        defect = _optional(table, "defect", "queue.defect", dict, {})
        rabbitmq = _optional(table, "rabbitmq", "queue.rabbitmq", dict, {})
        return cls(
            priority=QueuePriorityConfig.from_table(priority, "queue.priority"),
            reap=QueueReapConfig.from_table(reap, "queue.reap"),
            defect=QueueDefectConfig.from_table(defect, "queue.defect"),
            backend=_optional(table, "backend", "queue.backend", str, "postgres"),
            rabbitmq=QueueRabbitMqConfig.from_table(rabbitmq, "queue.rabbitmq"),
        )


@dataclass(frozen=True, slots=True)
class DesignInterviewConfig:
    """`[design.interview]`: how the DESIGN interview declares its defaults.

    `default_scope` decides whose appetite a question's default follows: `narrowest`
    (the default) rewrites a yes/no question that proposes an artefact the intake does
    not name from an affirmative default to "No", keeping the model's own default in
    the ledger beside it; `model` records the model's default unchanged.
    """

    default_scope: DefaultScope = DEFAULT_SCOPE

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "DesignInterviewConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [design.interview] key")
        raw = _optional(table, "default_scope", path, str, DEFAULT_SCOPE.value)
        try:
            return cls(default_scope=DefaultScope(raw))
        except ValueError as exc:
            allowed = ", ".join(scope.value for scope in DefaultScope)
            raise ConfigError(
                f"{path}.default_scope", f"must be one of {allowed}, got {raw!r}"
            ) from exc


@dataclass(frozen=True, slots=True)
class DesignResearchConfig:
    """`[design.research]`: what a research job does when no evidence can be obtained.

    `gate` (the default) parks a `research_evidence` gate for a person, as research always
    has. `record_gap` records the topic as not researched -- a `ResearchGapRecorded` event
    and a statement in the spec, never an invented source -- and lets DESIGN proceed
    (domain/research_gap.py). Evidence that exists is used either way, and evidence that
    exists but cannot be attributed still parks for a person.
    """

    on_unavailable: ResearchOnUnavailable = DEFAULT_RESEARCH_ON_UNAVAILABLE

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "DesignResearchConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [design.research] key")
        value = table.get("on_unavailable", DEFAULT_RESEARCH_ON_UNAVAILABLE.value)
        choices = tuple(policy.value for policy in ResearchOnUnavailable)
        if not isinstance(value, str) or value not in choices:
            raise ConfigError(f"{path}.on_unavailable", f"must be one of {choices}, got {value!r}")
        return cls(on_unavailable=ResearchOnUnavailable(value))


@dataclass(frozen=True, slots=True)
class DesignConfig:
    """`[design]`: how the DESIGN phase's own protocol behaves (not which engines run it,
    which is `[phases.design]`) -- how the interview declares its defaults
    (`[design.interview]`) and what research does without evidence (`[design.research]`)."""

    interview: DesignInterviewConfig = field(default_factory=DesignInterviewConfig)
    research: DesignResearchConfig = field(default_factory=DesignResearchConfig)

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "DesignConfig":
        """Read `[design]` from a whole parsed document or a project's stored config.
        Needs nothing else in it, so the interview handler can read its policy from the
        stored record without the `[project]` table a whole-document parse demands."""
        table = _optional(dict(data), "design", "design", dict, {})
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"design.{unknown[0]}", "is not a [design] table")
        interview = _optional(table, "interview", "design.interview", dict, {})
        research = _optional(table, "research", "design.research", dict, {})
        return cls(
            interview=DesignInterviewConfig.from_table(interview, "design.interview"),
            research=DesignResearchConfig.from_table(research, "design.research"),
        )


@dataclass(frozen=True, slots=True)
class BuildSlicingConfig:
    """`[build.slicing]`: how a large BUILD plan is grouped into the CDD layers (ADR-0092).

    `max_children` is the most children one group holds before the plan gains the next layer out
    (stories, then epics, phases, project). Lower slices finer and serialises more; higher
    keeps a plan flatter. At least 2: a group of one groups nothing.
    """

    max_children: int = DEFAULT_MAX_CHILDREN

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "BuildSlicingConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [build.slicing] key")
        value = table.get("max_children", DEFAULT_MAX_CHILDREN)
        if isinstance(value, bool) or not isinstance(value, int) or value < 2:
            raise ConfigError(
                f"{path}.max_children", f"must be an integer of at least 2, got {value!r}"
            )
        return cls(max_children=value)


@dataclass(frozen=True, slots=True)
class BuildConfig:
    """`[build]`: how the BUILD phase plans its work (not which engines run it, which is
    `[phases.build]`)."""

    slicing: BuildSlicingConfig = field(default_factory=BuildSlicingConfig)

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "BuildConfig":
        """Read `[build]` from a whole parsed document or a project's stored config; needs
        nothing else in it."""
        table = _optional(dict(data), "build", "build", dict, {})
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"build.{unknown[0]}", "is not a [build] table")
        slicing = _optional(table, "slicing", "build.slicing", dict, {})
        return cls(slicing=BuildSlicingConfig.from_table(slicing, "build.slicing"))


VISUAL_KEYS = ("max_regenerations", "max_feedback_chars", "require_assets_accepted")
DEFAULT_VISUAL_MAX_REGENERATIONS = 3
DEFAULT_VISUAL_MAX_FEEDBACK_CHARS = 2000


@dataclass(frozen=True, slots=True)
class VisualConfig:
    """`[visual]` (plan section 14.4): how the visual stage's review behaves.

    `max_regenerations` bounds how many times one asset may be regenerated (each is a new
    revision, and each paid one is reserved against the cycle cap), so a review that never
    settles cannot spend without end; `0` turns regeneration off. `max_feedback_chars`
    bounds the feedback folded into a regenerated prompt. `require_assets_accepted` is the
    visual-ready guard's evidence check: `vibey visual accept` needs every asset accepted
    or waived; a person can still waive the whole stage explicitly.
    """

    max_regenerations: int = DEFAULT_VISUAL_MAX_REGENERATIONS
    max_feedback_chars: int = DEFAULT_VISUAL_MAX_FEEDBACK_CHARS
    require_assets_accepted: bool = True

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "VisualConfig":
        raw = data.get("visual")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("visual", "must be a table")
        table = dict(raw)
        unknown = sorted(set(table) - set(VISUAL_KEYS))
        if unknown:
            raise ConfigError(f"visual.{unknown[0]}", "is not a [visual] key")
        regenerations = table.get("max_regenerations", DEFAULT_VISUAL_MAX_REGENERATIONS)
        if type(regenerations) is not int or regenerations < 0:
            raise ConfigError("visual.max_regenerations", "must be a non-negative integer")
        feedback = table.get("max_feedback_chars", DEFAULT_VISUAL_MAX_FEEDBACK_CHARS)
        if type(feedback) is not int or feedback < 1:
            raise ConfigError("visual.max_feedback_chars", "must be an integer of at least 1")
        return cls(
            max_regenerations=regenerations,
            max_feedback_chars=feedback,
            require_assets_accepted=_optional(
                table, "require_assets_accepted", "visual.require_assets_accepted", bool, True
            ),
        )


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


def _is_loopback_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1")


def _media_token_variable(provider_id: str) -> str:
    """The one environment variable a provider's token may come from: derived from its id,
    so a provider cannot be pointed at another provider's secret."""
    return f"{MEDIA_SECRET_VARIABLE_PREFIX}{provider_id.upper().replace('-', '_')}_TOKEN"


@dataclass(frozen=True, slots=True)
class MediaProviderConfig:
    """One `[media.providers.<id>]` table: a provider that speaks the vibey media
    protocol over HTTP. `token_env` names an environment variable; a secret is never
    written into the file (and never read from it)."""

    provider_id: str
    url: str
    weight: int = 1
    modalities: tuple[str, ...] = ("image",)
    output_formats: tuple[str, ...] = ("png",)
    external: bool = False
    declared_paid: bool = False
    cost_per_unit: float = 0.0
    region: str = "local"
    retention_policy: str = "unspecified"
    safety_policy: str = "default"
    long_running: bool = True
    reference_input_limit: int = 0
    token_env: str | None = None


@dataclass(frozen=True, slots=True)
class MediaConfig:
    """`[media]` (plan section 14.2): the visual stage's media generation.

    `generate` turns the per-asset generation jobs on (the visual stage is itself an
    opt-in the person made). Selection is `local_first`: a hosted provider is eligible
    only with `allow_external` (the explicit external-media consent) **and** a human's
    `declared_paid` on that provider whenever it costs anything, and every dollar it
    spends is counted against the cycle's cap.
    """

    mode: str = "local_first"
    generate: bool = True
    allow_external: bool = False
    max_cost_per_unit: float | None = None
    poll_seconds: int = DEFAULT_MEDIA_POLL_SECONDS
    providers: Mapping[str, MediaProviderConfig] = field(default_factory=dict)
    builtin_weight: int = 1

    def weight_of(self, provider_id: str) -> int:
        """The declared weight of a provider; zero for one nobody declared."""
        if provider_id == BUILTIN_MEDIA_PROVIDER:
            return self.builtin_weight
        declared = self.providers.get(provider_id)
        return 0 if declared is None else declared.weight

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaConfig":
        raw = data.get("media")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("media", "must be a table")
        table = dict(raw)
        unknown = sorted(set(table) - set(MEDIA_KEYS))
        if unknown:
            raise ConfigError(f"media.{unknown[0]}", "is not a [media] key")
        mode = _optional(table, "mode", "media.mode", str, "local_first")
        if mode not in MEDIA_MODES:
            raise ConfigError("media.mode", f"must be one of {MEDIA_MODES}")
        ceiling = table.get("max_cost_per_unit")
        if ceiling is not None and (
            isinstance(ceiling, bool) or not isinstance(ceiling, int | float) or ceiling < 0
        ):
            raise ConfigError("media.max_cost_per_unit", "must be a non-negative number")
        poll = table.get("poll_seconds", DEFAULT_MEDIA_POLL_SECONDS)
        if type(poll) is not int or poll < 1:
            raise ConfigError("media.poll_seconds", "must be an integer of at least 1")
        providers = _optional(table, "providers", "media.providers", dict, {})
        parsed: dict[str, MediaProviderConfig] = {}
        builtin_weight = 1
        for provider_id, body in providers.items():
            if not isinstance(provider_id, str) or not _MEDIA_PROVIDER_ID.fullmatch(provider_id):
                raise ConfigError("media.providers", f"{provider_id!r} is not a provider id")
            path = f"media.providers.{provider_id}"
            if not isinstance(body, dict):
                raise ConfigError(path, "must be a table")
            if provider_id == BUILTIN_MEDIA_PROVIDER:
                extra = sorted(set(body) - {"weight"})
                if extra:
                    raise ConfigError(
                        f"{path}.{extra[0]}",
                        "the built-in placeholder provider takes only a weight",
                    )
                builtin_weight = cls._weight(body, path)
                continue
            parsed[provider_id] = cls._provider(provider_id, body, path)
        return cls(
            mode=mode,
            generate=_optional(table, "generate", "media.generate", bool, True),
            allow_external=_optional(table, "allow_external", "media.allow_external", bool, False),
            max_cost_per_unit=None if ceiling is None else float(ceiling),
            poll_seconds=poll,
            providers=parsed,
            builtin_weight=builtin_weight,
        )

    @staticmethod
    def _weight(body: dict[str, Any], path: str) -> int:
        weight = body.get("weight", 1)
        if type(weight) is not int or weight < 0:
            raise ConfigError(f"{path}.weight", "must be a non-negative integer")
        return weight

    @classmethod
    def _provider(cls, provider_id: str, body: dict[str, Any], path: str) -> MediaProviderConfig:
        unknown = sorted(set(body) - set(MEDIA_PROVIDER_KEYS))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a media provider key")
        url = body.get("url")
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            raise ConfigError(f"{path}.url", "must be an http:// or https:// URL")
        external = _optional(body, "external", path, bool, False)
        if external and not url.startswith("https://"):
            raise ConfigError(f"{path}.url", "a hosted (external) provider must use https")
        cost = body.get("cost_per_unit", 0.0)
        if isinstance(cost, bool) or not isinstance(cost, int | float) or cost < 0:
            raise ConfigError(path, "'cost_per_unit' must be a non-negative number")
        declared_paid = _optional(body, "declared_paid", path, bool, False)
        if cost > 0 and not declared_paid:
            raise ConfigError(
                path,
                "a provider with a cost_per_unit needs declared_paid = true (sub-doctrine 8.b)",
            )
        if declared_paid and cost == 0:
            raise ConfigError(path, "declared_paid needs a cost_per_unit above zero to declare")
        token_env = body.get("token_env")
        if token_env is not None:
            if not isinstance(token_env, str) or not _ENV_NAME.fullmatch(token_env):
                raise ConfigError(path, "'token_env' must be an environment variable name")
            expected = _media_token_variable(provider_id)
            if token_env != expected:
                # A repository file must not be able to name an arbitrary variable of the
                # operator's environment and have it sent to a host it also names: the
                # operator opts in per provider by setting exactly this one.
                raise ConfigError(path, f"'token_env' must be {expected!r} for this provider")
            if urlsplit(url).username is not None or urlsplit(url).password is not None:
                raise ConfigError(
                    path, "'token_env' cannot be combined with credentials in the url"
                )
            if not (urlsplit(url).scheme == "https" or _is_loopback_url(url)):
                raise ConfigError(
                    path, "'token_env' is only sent over https, or to a loopback address"
                )
        reference = body.get("reference_input_limit", 0)
        if type(reference) is not int or reference < 0:
            raise ConfigError(path, "'reference_input_limit' must be a non-negative integer")
        return MediaProviderConfig(
            provider_id=provider_id,
            url=url.rstrip("/"),
            weight=cls._weight(body, path),
            modalities=cls._names(body, "modalities", path, ("image",), MEDIA_MODALITY_NAMES),
            output_formats=cls._names(body, "output_formats", path, ("png",), None),
            external=external,
            declared_paid=declared_paid,
            cost_per_unit=float(cost),
            region=_optional(body, "region", f"{path}.region", str, "local"),
            retention_policy=_optional(
                body, "retention_policy", f"{path}.retention_policy", str, "unspecified"
            ),
            safety_policy=_optional(body, "safety_policy", f"{path}.safety_policy", str, "default"),
            long_running=_optional(body, "long_running", path, bool, True),
            reference_input_limit=reference,
            token_env=token_env,
        )

    @staticmethod
    def _names(
        body: dict[str, Any],
        key: str,
        path: str,
        default: tuple[str, ...],
        allowed: tuple[str, ...] | None,
    ) -> tuple[str, ...]:
        value = body.get(key, list(default))
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(item, str) and item for item in value)
            or (allowed is not None and not set(value) <= set(allowed))
        ):
            expected = f" from {allowed}" if allowed else ""
            raise ConfigError(path, f"{key!r} must be a non-empty list of names{expected}")
        return tuple(value)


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


@dataclass(frozen=True, slots=True)
class EngineDispatchConfig:
    """`[engines]`'s dispatch keys (ADR-0079).

    `mode` is `singleton` (today's selection: the local tier whenever it has weight),
    `hybrid` (local engines fill their declared `slots` first; a paid engine takes a BUILD
    job only once every eligible local slot is occupied, the job has waited
    `overflow_after_seconds`, and fewer than `paid_daily_cap` overflows were recorded for
    the project this UTC day) or `auto` (one of the two, from the recorded measurement;
    `singleton` whenever there is none that is current).

    `paid_daily_cap` is a count and never a switch-off of the cap: there is no value that
    means "uncapped", because a paid declaration without a cap is lawful by one path only
    (sub-doctrine 8.b) and it is not this key. Zero means no paid overflow at all.
    """

    mode: str = DEFAULT_ENGINE_DISPATCH_MODE
    overflow_after_seconds: int = DEFAULT_OVERFLOW_AFTER_SECONDS
    paid_daily_cap: int = DEFAULT_PAID_DAILY_CAP
    slot_poll_seconds: int = DEFAULT_SLOT_POLL_SECONDS
    slots: Mapping[str, int] = field(default_factory=dict)
    auto_window_hours: int = DEFAULT_AUTO_WINDOW_HOURS
    auto_min_sessions: int = DEFAULT_AUTO_MIN_SESSIONS
    auto_min_contention: float = DEFAULT_AUTO_MIN_CONTENTION
    auto_max_age_hours: int = DEFAULT_AUTO_MAX_AGE_HOURS

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "EngineDispatchConfig":
        """Read the dispatch keys of `[engines]` from a whole parsed document or a project's
        stored config. A stored `engines` that is a list -- the Kubernetes resource's
        allow-list -- configures no dispatch, and reads as every default."""
        raw = data.get("engines")
        if raw is None or isinstance(raw, list):
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("engines", "must be a table")
        table = dict(raw)
        mode = _optional(table, "mode", "engines.mode", str, DEFAULT_ENGINE_DISPATCH_MODE)
        if mode not in ENGINE_DISPATCH_MODES:
            raise ConfigError("engines.mode", f"must be one of {ENGINE_DISPATCH_MODES}")
        contention = table.get("auto_min_contention", DEFAULT_AUTO_MIN_CONTENTION)
        if (
            isinstance(contention, bool)
            or not isinstance(contention, int | float)
            or not 0 <= contention <= 1
        ):
            raise ConfigError("engines.auto_min_contention", "must be a number from 0 to 1")
        slots = _optional(table, "slots", "engines.slots", dict, {})
        for engine, count in slots.items():
            if engine not in KNOWN_ENGINES:
                raise ConfigError("engines.slots", f"unknown engine {engine!r}")
            if type(count) is not int or count < 1:
                raise ConfigError(f"engines.slots.{engine}", "must be a positive integer")
        return cls(
            mode=mode,
            overflow_after_seconds=cls._whole(
                table, "overflow_after_seconds", DEFAULT_OVERFLOW_AFTER_SECONDS, 0
            ),
            paid_daily_cap=cls._whole(table, "paid_daily_cap", DEFAULT_PAID_DAILY_CAP, 0),
            slot_poll_seconds=cls._whole(table, "slot_poll_seconds", DEFAULT_SLOT_POLL_SECONDS, 1),
            slots=dict(slots),
            auto_window_hours=cls._whole(table, "auto_window_hours", DEFAULT_AUTO_WINDOW_HOURS, 1),
            auto_min_sessions=cls._whole(table, "auto_min_sessions", DEFAULT_AUTO_MIN_SESSIONS, 1),
            auto_min_contention=float(contention),
            auto_max_age_hours=cls._whole(
                table, "auto_max_age_hours", DEFAULT_AUTO_MAX_AGE_HOURS, 1
            ),
        )

    @staticmethod
    def _whole(table: dict[str, Any], key: str, default: int, minimum: int) -> int:
        value = table.get(key, default)
        # bool is an int to isinstance; a count written `true` is a mistake.
        if type(value) is not int or value < minimum:
            raise ConfigError(f"engines.{key}", f"must be an integer of at least {minimum}")
        return value


PUBLISH_MODES = ("off", "interview", "auto")
PUBLISH_VISIBILITIES = ("private", "public")
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
"""A branch, remote or owner name that cannot be read as a command-line option and holds no
space, quote or shell character: it is passed to `git` and `gh` as an argument."""


@dataclass(frozen=True, slots=True)
class PublishConfig:
    """`[publish]`: what happens to a finished project's work after REVIEW.

    Nothing leaves the machine unless `mode` says so. `off` (the default) finishes locally, as
    before. `interview` raises a `publish_interview` gate showing exactly what would be pushed
    and where, and waits for a person (or for a worker started with `--auto-publish`, which
    accepts the proposal as written). `auto` publishes the proposal without a gate.

    A project whose checkout has a remote gets its work pushed on its own branch and a pull
    request opened (`draft` says whether as a draft); one with no remote gets a new GitHub
    repository (`visibility`, under `owner`) and the work pushed to it. `private` and a draft
    pull request are the defaults: a public repository or a pull request ready for review is
    an explicit choice. Nothing here ever forces a push or touches the default branch.
    """

    mode: str = "off"
    visibility: str = "private"
    draft: bool = True
    base: str | None = None
    remote: str = "origin"
    owner: str | None = None

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "PublishConfig":
        """Read `[publish]` from a whole parsed document or a project's stored config."""
        raw = data.get("publish")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("publish", "must be a table")
        table = dict(raw)
        known = {"mode", "visibility", "draft", "base", "remote", "owner"}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ConfigError(
                f"publish.{unknown[0]}", f"is not a setting (known: {', '.join(sorted(known))})"
            )
        mode = _optional(table, "mode", "publish.mode", str, "off")
        if mode not in PUBLISH_MODES:
            raise ConfigError("publish.mode", f"must be one of {PUBLISH_MODES}")
        visibility = _optional(table, "visibility", "publish.visibility", str, "private")
        if visibility not in PUBLISH_VISIBILITIES:
            raise ConfigError("publish.visibility", f"must be one of {PUBLISH_VISIBILITIES}")
        draft = table.get("draft", True)
        if not isinstance(draft, bool):
            raise ConfigError("publish.draft", "must be true or false")
        return cls(
            mode=mode,
            visibility=visibility,
            draft=draft,
            base=cls._name(table, "base", None),
            remote=cls._name(table, "remote", "origin") or "origin",
            owner=cls._name(table, "owner", None),
        )

    @staticmethod
    def _name(table: dict[str, Any], key: str, default: str | None) -> str | None:
        value = table.get(key, default)
        if value is None:
            return None
        if not isinstance(value, str) or not _SAFE_NAME.fullmatch(value):
            raise ConfigError(
                f"publish.{key}",
                "must be a plain name (letters, digits, '.', '_', '-', '/'), not an option",
            )
        return value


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


def parse_toml_string(text: str) -> dict[str, Any]:
    return tomllib.loads(text)


def _require(table: dict[str, Any], key: str, path: str, type_: type) -> Any:
    if key not in table:
        raise ConfigError(path, f"missing required field {key!r}")
    value = table[key]
    if not isinstance(value, type_):
        raise ConfigError(path, f"{key!r} must be a {type_.__name__}, got {type(value).__name__}")
    return value


def _optional(table: dict[str, Any], key: str, path: str, type_: type, default: Any) -> Any:
    if key not in table:
        return default
    value = table[key]
    if not isinstance(value, type_):
        raise ConfigError(path, f"{key!r} must be a {type_.__name__}, got {type(value).__name__}")
    return value


def _parse_project(data: dict[str, Any]) -> ProjectConfig:
    table = _optional(data, "project", "project", dict, {})
    if "name" not in table:
        raise ConfigError("project.name", "missing required field 'name'")
    return ProjectConfig(
        name=_require(table, "name", "project.name", str),
        repo=_optional(table, "repo", "project.repo", str, "."),
        max_cycles=_optional(table, "max_cycles", "project.max_cycles", int, 10),
        strict_loopback=_optional(table, "strict_loopback", "project.strict_loopback", bool, False),
    )


def _parse_isolation(data: dict[str, Any]) -> IsolationConfig:
    table = _optional(data, "isolation", "isolation", dict, {})
    level = _optional(table, "level", "isolation.level", str, "worktree")
    if level not in VALID_ISOLATION_LEVELS:
        raise ConfigError(
            "isolation.level", f"must be one of {VALID_ISOLATION_LEVELS}, got {level!r}"
        )
    egress = _optional(table, "egress", "isolation.egress", list, [])
    try:
        EgressPolicy.parse(egress)
    except EgressRuleError as error:
        raise ConfigError("isolation.egress", str(error)) from error
    image = _optional(table, "image", "isolation.image", str, "")
    gate_image = _optional(table, "gate_image", "isolation.gate_image", str, "")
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
    vm_template = _optional(table, "vm_template", "isolation.vm_template", str, "").strip()
    if level == "vm":
        # No default template for the same reason as no default image: the guest's tools are
        # the project's call, and Lima never fetches one the operator did not name.
        if not vm_template:
            raise ConfigError("isolation.vm_template", "is required when isolation.level is vm")
        try:
            VmTemplateReference.check(vm_template)
        except ValueError as error:
            raise ConfigError("isolation.vm_template", str(error)) from error
    vm_limactl = _optional(table, "vm_limactl", "isolation.vm_limactl", str, "limactl").strip()
    if not vm_limactl or vm_limactl.startswith("-") or "\x00" in vm_limactl:
        raise ConfigError("isolation.vm_limactl", "must be a command name or path, not an option")
    sizes = {}
    for key, default in (("vm_cpus", 2), ("vm_memory_gib", 4), ("vm_disk_gib", 20)):
        size = _optional(table, key, f"isolation.{key}", int, default)
        if isinstance(size, bool) or size < 1:
            raise ConfigError(f"isolation.{key}", "must be a whole number of at least 1")
        sizes[key] = size
    return IsolationConfig(
        level=level,
        allow_push=_optional(table, "allow_push", "isolation.allow_push", bool, False),
        egress=tuple(egress),
        image=image.strip(),
        gate_image=gate_image.strip(),
        vm_template=vm_template,
        vm_limactl=vm_limactl,
        **sizes,
    )


def _parse_budget(data: dict[str, Any]) -> BudgetConfig:
    table = _optional(data, "budget", "budget", dict, {})
    return BudgetConfig(
        max_dollars_per_cycle=table.get("max_dollars_per_cycle"),
        max_dollars_total=table.get("max_dollars_total"),
        max_turns_per_item=table.get("max_turns_per_item"),
    )


def _unknown_engine(engine: str) -> str:
    # A function rather than a method: it is the one sentence three parsers share, and
    # this module's parsers are all module-level functions over the raw TOML dict.
    return f"unknown engine {engine!r}{RETIRED_ENGINES.get(engine, '')}"


def _parse_engines(data: dict[str, Any], features: FeaturesConfig) -> EnginesConfig:
    table = _optional(data, "engines", "engines", dict, {})
    # A local engine that is on by default stays in the pool unless its own switch is
    # declared off. None are today; the loop keeps that rule for when one is.
    on_by_default = tuple(
        engine for engine in sorted(LOCAL_ENGINES_ON_BY_DEFAULT) if features.enables(engine)
    )
    enabled = tuple(_optional(table, "enabled", "engines.enabled", list, list(DEFAULT_ENGINES)))
    for default in on_by_default:
        if default not in enabled:
            enabled = (*enabled, default)
    for engine in enabled:
        if engine not in KNOWN_ENGINES:
            raise ConfigError("engines.enabled", _unknown_engine(engine))
    weights = _optional(table, "weights", "engines.weights", dict, {})
    for engine in weights:
        if engine not in KNOWN_ENGINES:
            raise ConfigError("engines.weights", _unknown_engine(engine))
    local = _optional(table, "claudeloop_local", "engines.claudeloop_local", dict, {})
    invocation = _optional(table, "invocation", "engines.invocation", str, "subprocess")
    if invocation not in ENGINE_INVOCATIONS:
        raise ConfigError(
            "engines.invocation", f"must be one of {ENGINE_INVOCATIONS}, got {invocation!r}"
        )
    return EnginesConfig(
        enabled=enabled,
        weights=dict(weights),
        claudeloop_local=ClaudeloopLocalConfig.from_table(local, "engines.claudeloop_local"),
        invocation=invocation,
    )


def _parse_phase(table: dict[str, Any], path: str, default_effort: str) -> PhaseConfig:
    effort = _optional(table, "effort", f"{path}.effort", str, default_effort)
    if effort not in VALID_EFFORTS:
        raise ConfigError(f"{path}.effort", f"must be one of {VALID_EFFORTS}, got {effort!r}")
    engines_raw = table.get("engines")
    engines = tuple(engines_raw) if engines_raw is not None else None
    # A phase's engine list is not otherwise checked against the known engines, so a
    # retired one would be dropped without a word; it is refused instead (ADR-0078).
    for engine in engines or ():
        if engine in RETIRED_ENGINES:
            raise ConfigError(f"{path}.engines", _unknown_engine(engine))
    parallelism = table.get("parallelism")
    return PhaseConfig(effort=effort, engines=engines, parallelism=parallelism)


def _parse_phases(data: dict[str, Any]) -> PhasesConfig:
    table = _optional(data, "phases", "phases", dict, {})
    design = _optional(table, "design", "phases.design", dict, {})
    build = _optional(table, "build", "phases.build", dict, {})
    review = _optional(table, "review", "phases.review", dict, {})
    return PhasesConfig(
        design=_parse_phase(design, "phases.design", "high"),
        build=_parse_phase(build, "phases.build", "low"),
        review=_parse_phase(review, "phases.review", "high"),
    )


def _parse_provision(data: dict[str, Any]) -> ProvisionConfig:
    table = _optional(data, "provision", "provision", dict, {})
    plugins = tuple(_optional(table, "plugins", "provision.plugins", list, []))
    return ProvisionConfig(plugins=plugins)


def _parse_deploy(data: dict[str, Any]) -> DeployConfig:
    table = _optional(data, "deploy", "deploy", dict, {})
    return DeployConfig(
        enabled=_optional(table, "enabled", "deploy.enabled", bool, False),
        target=_optional(table, "target", "deploy.target", str, "openstack"),
        iac=_optional(table, "iac", "deploy.iac", str, "bicep"),
    )


def _parse_notifications(data: dict[str, Any]) -> NotificationsConfig:
    table = _optional(data, "notifications", "notifications", dict, {})
    raw_webhooks = _optional(table, "webhooks", "notifications.webhooks", list, [])
    webhooks: list[NotificationWebhookConfig] = []
    for index, raw_webhook in enumerate(raw_webhooks):
        path = f"notifications.webhooks[{index}]"
        if not isinstance(raw_webhook, dict):
            raise ConfigError(path, "must be a table")
        url = _require(raw_webhook, "url", f"{path}.url", str).strip()
        if not url:
            raise ConfigError(f"{path}.url", "must not be empty")
        secret = raw_webhook.get("secret")
        if secret is not None and not isinstance(secret, str):
            raise ConfigError(f"{path}.secret", "must be a str or omitted")
        webhooks.append(NotificationWebhookConfig(url=url, secret=secret))
    return NotificationsConfig(
        enabled=_optional(table, "enabled", "notifications.enabled", bool, False),
        webhooks=tuple(webhooks),
        messaging=_optional(table, "messaging", "notifications.messaging", bool, True),
        email_to=_recipients(table, "email_to"),
        sms_to=_recipients(table, "sms_to"),
        remind_after_seconds=_count(
            table, "remind_after_seconds", "notifications", DEFAULT_REMIND_AFTER_SECONDS
        ),
        remind_every_seconds=_count(
            table, "remind_every_seconds", "notifications", DEFAULT_REMIND_EVERY_SECONDS
        ),
        max_reminders=_count(table, "max_reminders", "notifications", DEFAULT_MAX_REMINDERS),
        sweep_interval_seconds=_count(
            table, "sweep_interval_seconds", "notifications", DEFAULT_SWEEP_INTERVAL_SECONDS
        ),
    )


def _recipients(table: dict[str, Any], key: str) -> tuple[str, ...]:
    """A `[notifications]` recipient list: strings only, blanks dropped, each stripped. A
    module-level function beside the other `_parse_*` helpers it serves (see `_count`)."""
    raw = _optional(table, key, f"notifications.{key}", list, [])
    recipients: list[str] = []
    for index, item in enumerate(raw):
        if not isinstance(item, str):
            raise ConfigError(f"notifications.{key}[{index}]", "must be a str")
        if item.strip():
            recipients.append(item.strip())
    return tuple(recipients)


def _count(table: dict[str, Any], key: str, section: str, default: int) -> int:
    """An integer key, refusing a bool: `true` is an int to isinstance, and a count written
    `true` is a mistake. A module-level function beside the other `_parse_*` helpers it
    serves, which are functions for the same reason: the schema's parsing is one module's
    private vocabulary, not an object anything else holds."""
    value = table.get(key, default)
    if type(value) is not int:
        raise ConfigError(f"{section}.{key}", f"must be a int, got {type(value).__name__}")
    return value


def _parse_otlp(telemetry: dict[str, Any]) -> OtlpConfig:
    table = _optional(telemetry, "otlp", "telemetry.otlp", dict, {})
    unknown = set(table) - _OTLP_KEYS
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
        enabled=_optional(table, "enabled", "telemetry.otlp", bool, False),
        endpoint=endpoint,
        protocol=_otlp_str(table, "protocol", "http/protobuf"),
        headers_env=_otlp_str(table, "headers_env", DEFAULT_OTLP_HEADERS_ENV),
        service_name=_otlp_str(table, "service_name", DEFAULT_OTLP_SERVICE_NAME),
        metric_interval_seconds=_count(
            table,
            "metric_interval_seconds",
            "telemetry.otlp",
            DEFAULT_OTLP_METRIC_INTERVAL_SECONDS,
        ),
        timeout_seconds=_count(
            table, "timeout_seconds", "telemetry.otlp", DEFAULT_OTLP_TIMEOUT_SECONDS
        ),
    )


def parse_otlp_config(telemetry: dict[str, Any]) -> OtlpConfig:
    """`[telemetry.otlp]` out of a `[telemetry]` table (the person's own file reads it this way,
    because a project's file is not trusted with it; see `vibey.bootstrap.engine.bootstrap`)."""
    return _parse_otlp(telemetry)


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


def _otlp_str(table: dict[str, Any], key: str, default: str) -> str:
    value = table.get(key, default)
    if not isinstance(value, str):
        raise ConfigError(f"telemetry.otlp.{key}", f"must be a str, got {type(value).__name__}")
    return value


def _parse_telemetry(data: dict[str, Any]) -> TelemetryConfig:
    table = _optional(data, "telemetry", "telemetry", dict, {})
    export_path = table.get("export_path")
    if export_path is not None and not isinstance(export_path, str):
        raise ConfigError("telemetry.export_path", "must be a str or omitted")
    return TelemetryConfig(
        enabled=_optional(table, "enabled", "telemetry.enabled", bool, True),
        export_path=export_path,
        otlp=_parse_otlp(table),
        max_spans=_count(table, "max_spans", "telemetry", DEFAULT_TELEMETRY_MAX_SPANS),
        max_samples=_count(table, "max_samples", "telemetry", DEFAULT_TELEMETRY_MAX_SAMPLES),
    )


def _parse_features(data: dict[str, Any]) -> FeaturesConfig:
    table = _optional(data, "features", "features", dict, {})
    return FeaturesConfig(
        gptossloop=_optional(table, "gptossloop", "features.gptossloop", bool, False),
        qwenloop=_optional(table, "qwenloop", "features.qwenloop", bool, False),
        claudeloop_local=_optional(
            table, "claudeloop_local", "features.claudeloop_local", bool, False
        ),
    )


def _parse_qwenloop(data: dict[str, Any]) -> QwenloopConfig:
    table = _optional(data, "qwenloop", "qwenloop", dict, {})
    backend = _optional(table, "backend", "qwenloop.backend", str, "auto")
    if backend not in {"auto", "llama.cpp", "vllm"}:
        raise ConfigError("qwenloop.backend", "must be one of ('auto', 'llama.cpp', 'vllm')")
    result = QwenloopConfig(
        backend=backend,
        portable_profile=_optional(
            table, "portable_profile", "qwenloop.portable_profile", str, "qwen2.5-coder-14b-q5-k-m"
        ),
        nvidia_profile=_optional(
            table, "nvidia_profile", "qwenloop.nvidia_profile", str, "qwen2.5-coder-14b-bf16"
        ),
        idle_timeout_seconds=_optional(
            table, "idle_timeout_seconds", "qwenloop.idle_timeout_seconds", int, 900
        ),
        startup_timeout_seconds=_optional(
            table, "startup_timeout_seconds", "qwenloop.startup_timeout_seconds", int, 180
        ),
        context_window=_optional(table, "context_window", "qwenloop.context_window", int, 32_768),
    )
    if result.idle_timeout_seconds < 0:
        raise ConfigError("qwenloop.idle_timeout_seconds", "must be non-negative")
    if result.startup_timeout_seconds <= 0 or result.context_window <= 0:
        raise ConfigError("qwenloop", "startup_timeout_seconds and context_window must be positive")
    return result


def _parse_tracker(data: dict[str, Any]) -> TrackerConfig:
    table = _optional(data, "tracker", "tracker", dict, {})
    return TrackerConfig(
        url=_optional(table, "url", "tracker.url", str, None),
        token=_optional(table, "token", "tracker.token", str, None),
        workspace_slug=_optional(table, "workspace_slug", "tracker.workspace_slug", str, None),
        project_id=_optional(table, "project_id", "tracker.project_id", str, None),
    )


def _parse_docs(data: dict[str, Any]) -> DocsConfig:
    table = _optional(data, "docs", "docs", dict, {})
    book_id = table.get("book_id")
    if book_id is not None and (isinstance(book_id, bool) or not isinstance(book_id, int)):
        raise ConfigError("docs.book_id", "must be an integer or omitted")
    return DocsConfig(
        url=_optional(table, "url", "docs.url", str, None),
        token_id=_optional(table, "token_id", "docs.token_id", str, None),
        token_secret=_optional(table, "token_secret", "docs.token_secret", str, None),
        book_id=book_id,
    )


def _parse_secrets(data: dict[str, Any]) -> SecretsConfig:
    table = _optional(data, "secrets", "secrets", dict, {})
    return SecretsConfig(
        url=_optional(table, "url", "secrets.url", str, None),
        token=_optional(table, "token", "secrets.token", str, None),
    )


def _parse_files(data: dict[str, Any]) -> FilesConfig:
    table = _optional(data, "files", "files", dict, {})
    return FilesConfig(
        url=_optional(table, "url", "files.url", str, None),
        user=_optional(table, "user", "files.user", str, None),
        password=_optional(table, "password", "files.password", str, None),
    )


def _parse_email(data: dict[str, Any]) -> EmailConfig:
    table = _optional(data, "email", "email", dict, {})
    smtp_port = table.get("smtp_port")
    if smtp_port is not None and (isinstance(smtp_port, bool) or not isinstance(smtp_port, int)):
        raise ConfigError("email.smtp_port", "must be an integer or omitted")
    return EmailConfig(
        smtp_host=_optional(table, "smtp_host", "email.smtp_host", str, None),
        smtp_port=smtp_port,
        username=_optional(table, "username", "email.username", str, None),
        password=_optional(table, "password", "email.password", str, None),
        from_email=_optional(table, "from_email", "email.from_email", str, None),
    )


def _parse_sms(data: dict[str, Any]) -> SmsConfig:
    table = _optional(data, "sms", "sms", dict, {})
    return SmsConfig(
        url=_optional(table, "url", "sms.url", str, None),
        username=_optional(table, "username", "sms.username", str, None),
        password=_optional(table, "password", "sms.password", str, None),
        sender=_optional(table, "sender", "sms.sender", str, None),
    )


def _parse_messaging(data: dict[str, Any]) -> MessagingConfig:
    table = _optional(data, "messaging", "messaging", dict, {})
    return MessagingConfig(
        url=_optional(table, "url", "messaging.url", str, None),
        token=_optional(table, "token", "messaging.token", str, None),
        room_id=_optional(table, "room_id", "messaging.room_id", str, None),
    )


def _parse_config_store(data: dict[str, Any]) -> ConfigStoreConfig:
    table = _optional(data, "config_store", "config_store", dict, {})
    return ConfigStoreConfig(
        url=_optional(table, "url", "config_store.url", str, None),
        token=_optional(table, "token", "config_store.token", str, None),
        project_id=_optional(table, "project_id", "config_store.project_id", str, None),
        environment=_optional(table, "environment", "config_store.environment", str, "dev"),
    )


def _parse_cache(data: dict[str, Any]) -> CacheConfig:
    table = _optional(data, "cache", "cache", dict, {})
    return CacheConfig(
        url=_optional(table, "url", "cache.url", str, None),
    )


def _parse_bus(data: dict[str, Any]) -> BusConfig:
    table = _optional(data, "bus", "bus", dict, {})
    mode = _optional(table, "mode", "bus.mode", str, "auto")
    if mode not in {"auto", "singleton", "multiplexer", "hybrid"}:
        raise ConfigError("bus.mode", "must be 'auto', 'singleton', 'multiplexer', or 'hybrid'")
    concurrency = _optional(table, "hybrid_concurrency", "bus.hybrid_concurrency", int, 4)
    if isinstance(concurrency, bool) or concurrency <= 0:
        raise ConfigError("bus.hybrid_concurrency", "must be a positive integer")
    prefix = _optional(table, "prefix", "bus.prefix", str, "vibey")
    if _BUS_PREFIX.fullmatch(prefix) is None:
        raise ConfigError(
            "bus.prefix", "must start with a lowercase letter, then at most 31 of a-z 0-9 _ -"
        )
    return BusConfig(
        amqp_url=_optional(table, "amqp_url", "bus.amqp_url", str, None),
        prefix=prefix,
        url=_optional(table, "url", "bus.url", str, None),
        username=_optional(table, "username", "bus.username", str, None),
        password=_optional(table, "password", "bus.password", str, None),
        vhost=_optional(table, "vhost", "bus.vhost", str, "/"),
        mode=mode,
        hybrid_concurrency=concurrency,
    )


def _parse_blob(data: dict[str, Any]) -> BlobConfig:
    table = _optional(data, "blob", "blob", dict, {})
    return BlobConfig(
        url=_optional(table, "url", "blob.url", str, None),
        access_key=_optional(table, "access_key", "blob.access_key", str, None),
        secret_key=_optional(table, "secret_key", "blob.secret_key", str, None),
        region=_optional(table, "region", "blob.region", str, "us-east-1"),
    )


def _parse_siem(data: dict[str, Any]) -> SiemConfig:
    table = _optional(data, "siem", "siem", dict, {})
    return SiemConfig(
        url=_optional(table, "url", "siem.url", str, None),
        username=_optional(table, "username", "siem.username", str, None),
        password=_optional(table, "password", "siem.password", str, None),
        index=_optional(table, "index", "siem.index", str, "vibey-audit"),
    )


def parse_config(data: dict[str, Any]) -> VibeyConfig:
    """Validate an already-parsed TOML dict and build a VibeyConfig.

    Raises ConfigError on the first violation found.
    """
    features = _parse_features(data)
    engines = _parse_engines(data, features)
    phase_engines = (
        *(
            _optional(
                _optional(data, "phases", "phases", dict, {}), "design", "phases.design", dict, {}
            ).get("engines")
            or []
        ),
        *(
            _optional(
                _optional(data, "phases", "phases", dict, {}), "build", "phases.build", dict, {}
            ).get("engines")
            or []
        ),
        *(
            _optional(
                _optional(data, "phases", "phases", dict, {}), "review", "phases.review", dict, {}
            ).get("engines")
            or []
        ),
    )
    for engine, key in LOCAL_ENGINE_FEATURES.items():
        if not features.enables(engine) and (engine in engines.enabled or engine in phase_engines):
            hint = _SWITCH_HINTS.get(engine, "")
            raise ConfigError(
                f"features.{key}", f"must be true before {engine} can be requested{hint}"
            )
    if "enabled" not in _optional(data, "engines", "engines", dict, {}):
        # An omitted pool is the default pool plus every local engine switched on.
        switched_on = tuple(e for e in LOCAL_ENGINE_FEATURES if features.enables(e))
        unique_enabled: list[str] = []
        for e in (*engines.enabled, *switched_on):
            if e not in unique_enabled:
                unique_enabled.append(e)
        engines = replace(engines, enabled=tuple(unique_enabled))
    return VibeyConfig(
        project=_parse_project(data),
        isolation=_parse_isolation(data),
        budget=_parse_budget(data),
        engines=engines,
        phases=_parse_phases(data),
        provision=_parse_provision(data),
        deploy=_parse_deploy(data),
        notifications=_parse_notifications(data),
        telemetry=_parse_telemetry(data),
        features=features,
        qwenloop=_parse_qwenloop(data),
        tracker=_parse_tracker(data),
        docs=_parse_docs(data),
        secrets=_parse_secrets(data),
        files=_parse_files(data),
        email=_parse_email(data),
        sms=_parse_sms(data),
        messaging=_parse_messaging(data),
        config_store=_parse_config_store(data),
        cache=_parse_cache(data),
        bus=_parse_bus(data),
        blob=_parse_blob(data),
        siem=_parse_siem(data),
        surfaces=SurfacesConfig.from_table(
            _optional(data, "surfaces", "surfaces", dict, {}), "surfaces"
        ),
        queue=QueueConfig.from_data(data),
        design=DesignConfig.from_data(data),
        build=BuildConfig.from_data(data),
        engine_dispatch=EngineDispatchConfig.from_data(data),
        publish=PublishConfig.from_data(data),
        media=MediaConfig.from_data(data),
        visual=VisualConfig.from_data(data),
    )


def load_config_from_string(text: str) -> VibeyConfig:
    return parse_config(parse_toml_string(text))
