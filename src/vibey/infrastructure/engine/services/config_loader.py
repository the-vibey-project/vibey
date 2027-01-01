# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import os
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine_plan import EnginePlan
from vibey.domain.engine.services.gate_timeout_policy import GateTimeoutPolicy
from vibey.domain.engine.services.loop_profile_declaration import LoopProfileDeclaration
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.config_loader_interface import (
    ConfigLoaderInterface,
)
from vibey.infrastructure.engine.services.local_engines import LocalEngines
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.engine_dispatch_config_loader import (
        EngineDispatchConfigLoader,
    )
    from vibey.infrastructure.engine.services.environment_config_loader import (
        EnvironmentConfigLoader,
    )
    from vibey.infrastructure.engine.services.measure_config_loader import MeasureConfigLoader
    from vibey.infrastructure.engine.services.queue_config_loader import QueueConfigLoader


class ConfigLoader(ConfigLoaderInterface):
    """The module-level members that lived in `vibey.infrastructure.engine.services.config_loader`."""

    DESIGN_RESEARCH_ON_UNAVAILABLE_ENV = "VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE"

    """Overrides `[design.research] on_unavailable`; `vibey worker --auto-record-research-gaps` sets
it to `record_gap` for that worker."""

    RUNTIME_CONFIG_KEYS = (
        "notifications",
        "telemetry",
        "gates",
        "engine_environment",
        # `[loop_profile]`: the loop service profile that gives this project's isolation and
        # engine_environment in service mode (ADR-0139).
        "loop_profile",
        "design",
        # How a large BUILD plan is grouped into the CDD layers (ADR-0092); read from the stored
        # project config when the plan is made.
        "build",
        # Which gate kinds may resolve to their default after waiting (12.d: declared, never
        # assumed). Validated below so a kind that cannot time out is refused at `vibey new`.
        "human_gates",
        # What happens to a finished project's work after REVIEW (off unless declared). Without this
        # entry `[publish]` in vibey.toml is never copied into the project, and nothing publishes.
        "publish",
        # `container` isolation: the image, the gate's image and the egress allow-list. Copied so the
        # worker can read it off the record (`ContainerIsolation.from_config`); validated by
        # `parse_config` below, so a container level without its images is refused at `vibey new`.
        "isolation",
        # `[media]`: the visual stage's media providers and the external-media consent. Copied so
        # the `visual.media.*` handlers read it off the record; validated by `parse_config`.
        "media",
        # `[visual]`: how the visual stage's review behaves (regeneration bound, the guard's asset
        # evidence). Copied so the review handlers and `vibey visual accept` read it off the record.
        "visual",
        # `[deploy]`: which cloud the synthesized deployment spec targets. Copied so the worker
        # can read it off the record; validated by `parse_config`, so a target with no adapter is
        # refused at `vibey new`.
        "deploy",
        # `[ledger]`: whether the ledger is rotated into sealed segments (vibey#114). Copied so
        # the sweep reads it off the record; validated by `parse_config`.
        "ledger",
    )

    _SURFACE_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("tracker", "url", "VIBEY_TRACKER_URL", str),
        ("tracker", "token", "VIBEY_TRACKER_TOKEN", str),
        ("tracker", "workspace_slug", "VIBEY_TRACKER_WORKSPACE_SLUG", str),
        ("tracker", "project_id", "VIBEY_TRACKER_PROJECT_ID", str),
        ("docs", "url", "VIBEY_DOCS_URL", str),
        ("docs", "token_id", "VIBEY_DOCS_TOKEN_ID", str),
        ("docs", "token_secret", "VIBEY_DOCS_TOKEN_SECRET", str),
        ("docs", "book_id", "VIBEY_DOCS_BOOK_ID", int),
        ("secrets", "url", "VIBEY_SECRETS_URL", str),
        ("secrets", "token", "VIBEY_SECRETS_TOKEN", str),
        ("files", "url", "VIBEY_FILES_URL", str),
        ("files", "user", "VIBEY_FILES_USER", str),
        ("files", "password", "VIBEY_FILES_PASSWORD", str),
        ("email", "smtp_host", "VIBEY_EMAIL_SMTP_HOST", str),
        ("email", "smtp_port", "VIBEY_EMAIL_SMTP_PORT", int),
        ("email", "username", "VIBEY_EMAIL_USERNAME", str),
        ("email", "password", "VIBEY_EMAIL_PASSWORD", str),
        ("email", "from_email", "VIBEY_EMAIL_FROM", str),
        ("sms", "url", "VIBEY_SMS_URL", str),
        ("sms", "username", "VIBEY_SMS_USERNAME", str),
        ("sms", "password", "VIBEY_SMS_PASSWORD", str),
        ("sms", "sender", "VIBEY_SMS_SENDER", str),
        ("messaging", "url", "VIBEY_MESSAGING_URL", str),
        ("messaging", "token", "VIBEY_MESSAGING_TOKEN", str),
        ("messaging", "room_id", "VIBEY_MESSAGING_ROOM_ID", str),
        ("config_store", "url", "VIBEY_CONFIG_STORE_URL", str),
        ("config_store", "token", "VIBEY_CONFIG_STORE_TOKEN", str),
        ("config_store", "project_id", "VIBEY_CONFIG_STORE_PROJECT_ID", str),
        ("config_store", "environment", "VIBEY_CONFIG_STORE_ENVIRONMENT", str),
        ("cache", "url", "VIBEY_CACHE_URL", str),
        ("bus", "url", "VIBEY_BUS_URL", str),
        ("bus", "username", "VIBEY_BUS_USERNAME", str),
        ("bus", "password", "VIBEY_BUS_PASSWORD", str),
        ("bus", "amqp_url", "VIBEY_BUS_AMQP_URL", str),
        ("bus", "prefix", "VIBEY_BUS_PREFIX", str),
        ("blob", "url", "VIBEY_BLOB_URL", str),
        ("blob", "access_key", "VIBEY_BLOB_ACCESS_KEY", str),
        ("blob", "secret_key", "VIBEY_BLOB_SECRET_KEY", str),
        ("blob", "region", "VIBEY_BLOB_REGION", str),
        ("siem", "url", "VIBEY_SIEM_URL", str),
        ("siem", "username", "VIBEY_SIEM_USERNAME", str),
        ("siem", "password", "VIBEY_SIEM_PASSWORD", str),
        ("siem", "index", "VIBEY_SIEM_INDEX", str),
        ("surfaces", "adapter_timeout_seconds", "VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS", int),
        ("bus", "vhost", "VIBEY_BUS_VHOST", str),
        ("queue", "backend", "VIBEY_QUEUE_BACKEND", str),
        ("engines", "invocation", "VIBEY_ENGINE_INVOCATION", str),
        ("loop_services", "root", "VIBEY_LOOP_SERVICES_ROOT", str),
        ("loop_services", "state_dir", "VIBEY_LOOP_SERVICES_STATE_DIR", str),
        ("surfaces", "transport", "VIBEY_SURFACES_TRANSPORT", str),
        ("surfaces", "read_timeout_seconds", "VIBEY_SURFACES_READ_TIMEOUT_SECONDS", int),
        ("surfaces", "write_timeout_seconds", "VIBEY_SURFACES_WRITE_TIMEOUT_SECONDS", int),
        ("surfaces", "operation_timeout_seconds", "VIBEY_SURFACES_OPERATION_TIMEOUT_SECONDS", int),
        ("surfaces", "delivery_limit", "VIBEY_SURFACES_DELIVERY_LIMIT", int),
        ("surfaces", "read_prefetch", "VIBEY_SURFACES_READ_PREFETCH", int),
        ("surfaces", "lane_retune_seconds", "VIBEY_SURFACES_LANE_RETUNE_SECONDS", int),
        ("surfaces", "inline_max_bytes", "VIBEY_SURFACES_INLINE_MAX_BYTES", int),
        (
            "surfaces.cache",
            "memo_max_entries",
            "VIBEY_SURFACES_CACHE_MEMO_MAX_ENTRIES",
            int,
        ),
    )

    _QUEUE_REAP_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("queue.reap", "enabled", "VIBEY_QUEUE_REAP_ENABLED", bool),
        ("queue.reap", "interval_seconds", "VIBEY_QUEUE_REAP_INTERVAL_SECONDS", int),
        ("queue.reap", "lease_grace_seconds", "VIBEY_QUEUE_REAP_LEASE_GRACE_SECONDS", int),
        ("queue.reap", "stale_ready_seconds", "VIBEY_QUEUE_REAP_STALE_READY_SECONDS", int),
        ("queue.reap", "dead_letter_min_depth", "VIBEY_QUEUE_REAP_DEAD_LETTER_MIN_DEPTH", int),
        ("queue.reap", "dead_letter_peek_limit", "VIBEY_QUEUE_REAP_DEAD_LETTER_PEEK_LIMIT", int),
        ("queue.reap", "owned_queue_pattern", "VIBEY_QUEUE_REAP_OWNED_QUEUE_PATTERN", str),
        (
            "queue.reap",
            "dead_letter_queue_pattern",
            "VIBEY_QUEUE_REAP_DEAD_LETTER_QUEUE_PATTERN",
            str,
        ),
        ("queue.reap", "policy_name", "VIBEY_QUEUE_REAP_POLICY_NAME", str),
        ("queue.reap", "policy_priority", "VIBEY_QUEUE_REAP_POLICY_PRIORITY", int),
        (
            "queue.reap",
            "consumer_timeout_seconds",
            "VIBEY_QUEUE_REAP_CONSUMER_TIMEOUT_SECONDS",
            int,
        ),
        ("queue.reap", "delivery_limit", "VIBEY_QUEUE_REAP_DELIVERY_LIMIT", int),
    )

    _QUEUE_DEFECT_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("queue.defect", "identical_failures", "VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES", int),
    )

    _DESIGN_RESEARCH_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("design.research", "on_unavailable", DESIGN_RESEARCH_ON_UNAVAILABLE_ENV, str),
    )

    _ENGINE_DISPATCH_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("engines", "mode", "VIBEY_ENGINES_MODE", str),
        ("engines", "overflow_after_seconds", "VIBEY_ENGINES_OVERFLOW_AFTER_SECONDS", int),
        ("engines", "paid_daily_cap", "VIBEY_ENGINES_PAID_DAILY_CAP", int),
    )

    _MEASURE_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("measure", "fleet_project_id", "VIBEY_MEASURE_FLEET_PROJECT_ID", str),
        ("measure", "sample_seconds", "VIBEY_MEASURE_SAMPLE_SECONDS", int),
        ("measure", "family_telemetry", "VIBEY_MEASURE_FAMILY_TELEMETRY", bool),
        ("measure", "family_spans", "VIBEY_MEASURE_FAMILY_SPANS", bool),
        ("measure", "logs", "VIBEY_MEASURE_LOGS", list),
        ("measure", "amqp_queues", "VIBEY_MEASURE_AMQP_QUEUES", list),
    )

    _ENGINE_EVIDENCE_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("engines.evidence", "enabled", "VIBEY_ENGINES_EVIDENCE_ENABLED", bool),
        ("engines.evidence", "floor", "VIBEY_ENGINES_EVIDENCE_FLOOR", float),
        ("engines.evidence", "ceiling", "VIBEY_ENGINES_EVIDENCE_CEILING", float),
        ("engines.evidence", "min_samples", "VIBEY_ENGINES_EVIDENCE_MIN_SAMPLES", int),
        ("engines.evidence", "success_share", "VIBEY_ENGINES_EVIDENCE_SUCCESS_SHARE", float),
        ("engines.evidence", "window", "VIBEY_ENGINES_EVIDENCE_WINDOW", int),
    )
    _TELEMETRY_ENV_VARS: tuple[tuple[str, str, str, type], ...] = (
        ("telemetry", "max_spans", "VIBEY_TELEMETRY_MAX_SPANS", int),
        ("telemetry", "max_samples", "VIBEY_TELEMETRY_MAX_SAMPLES", int),
    )

    _TRUE: Final = frozenset({"1", "true", "yes", "on"})

    _FALSE: Final = frozenset({"0", "false", "no", "off"})

    @staticmethod
    def apply_env_overrides(
        data: dict[str, Any],
        environ: Mapping[str, str] = os.environ,
        *,
        variables: tuple[tuple[str, str, str, type], ...] | None = None,
    ) -> dict[str, Any]:
        """Overlay surface, `[queue.reap]`, `[queue.defect]`, `[design.research]` and
        `[engines]` dispatch, `[telemetry]` cap and `[measure]` environment variables onto parsed
        TOML data, in place. A dotted table name is a nested table. A `list` entry is stored as
        its raw text, which the domain parser splits. `variables` narrows the overlay to those entries."""
        for table, key, variable, cast in variables or (
            *ConfigLoader._SURFACE_ENV_VARS,
            *ConfigLoader._QUEUE_REAP_ENV_VARS,
            *ConfigLoader._QUEUE_DEFECT_ENV_VARS,
            *ConfigLoader._DESIGN_RESEARCH_ENV_VARS,
            *ConfigLoader._ENGINE_DISPATCH_ENV_VARS,
            *ConfigLoader._ENGINE_EVIDENCE_ENV_VARS,
            *ConfigLoader._TELEMETRY_ENV_VARS,
            *ConfigLoader._MEASURE_ENV_VARS,
        ):
            raw = environ.get(variable)
            if raw is None or not raw.strip():
                continue
            section: Any = data
            for part in table.split("."):
                section = section.setdefault(part, {})
                if not isinstance(section, dict):
                    raise ValueError(f"{table} must be a table")
            value = raw.strip()
            if cast is int:
                try:
                    section[key] = int(value)
                except ValueError:
                    raise ValueError(f"{variable} must be an integer") from None
            elif cast is float:
                try:
                    section[key] = float(value)
                except ValueError:
                    raise ValueError(f"{variable} must be a number") from None
            elif cast is bool:
                lowered = value.lower()
                if lowered not in ConfigLoader._TRUE | ConfigLoader._FALSE:
                    raise ValueError(f"{variable} must be a boolean value")
                section[key] = lowered in ConfigLoader._TRUE
            else:
                section[key] = value
        return data

    @staticmethod
    def _apply_local_switches(data: dict[str, Any], environ: Mapping[str, str]) -> None:
        """Every local engine's environment switch overrides its `[features]` key -- the same
        switches, from the same table, `LocalEngineSettings` reads for the worker. Unlike that
        resolver, validation refuses a value that is not a boolean at all."""
        for switch in LocalEngines.LOCAL_ENGINE_SWITCHES:
            override = environ.get(switch.env_var)
            if override is None:
                continue
            normalized = override.strip().lower()
            if normalized not in {"0", "1", "false", "true", "no", "yes", "off", "on"}:
                raise ValueError(f"{switch.env_var} must be a boolean value")
            features = data.setdefault("features", {})
            if not isinstance(features, dict):
                raise ValueError("features must be a table")
            features[switch.feature_key] = normalized in {"1", "true", "yes", "on"}

    @staticmethod
    def load_config_from_path(path: Path, environ: Mapping[str, str] = os.environ) -> VibeyConfig:
        data = Config.parse_toml_string(path.read_text())
        ConfigLoader._apply_local_switches(data, environ)
        ConfigLoader.apply_env_overrides(data, environ)
        return Config.parse_config(data)

    @staticmethod
    def load_config_from_environment(environ: Mapping[str, str] = os.environ) -> VibeyConfig:
        """The configuration the environment alone declares: no vibey.toml has to exist.

        Module-level beside `load_config_from_path`, which callers already import as a function;
        `StartupConfigResolver` composes the two. `parse_config` refuses a document with no
        `[project] name`, so the project is named `environment`, the way
        `load_runtime_config_from_path` names its own.
        """
        data: dict[str, Any] = {"project": {"name": "environment"}}
        ConfigLoader._apply_local_switches(data, environ)
        ConfigLoader.apply_env_overrides(data, environ)
        return Config.parse_config(data)

    @staticmethod
    def load_runtime_config_from_path(path: Path) -> dict[str, object]:
        """Load the opt-in runtime tables copied into a project's stored config.

        ``vibey new`` historically stores a small JSON config rather than the
        whole TOML document.  Keep that compatibility shape, but make the
        notification and telemetry tables in ``vibey.toml`` effective at runtime.
        A missing file is normal for projects created with CLI-only settings.
        Other TOML errors remain visible to the caller so an operator cannot
        believe a malformed configuration was accepted.
        """
        if not path.is_file():
            return {}
        data = Config.parse_toml_string(path.read_text())
        runtime = {key: data[key] for key in ConfigLoader.RUNTIME_CONFIG_KEYS if key in data}
        engines = data.get("engines")
        if isinstance(engines, dict):
            # Only `[engines]`'s dispatch keys (ADR-0079) are the worker's to read from the
            # record; the pool and its weights stay vibey.toml's, as they always have.
            dispatch = {key: engines[key] for key in Config.ENGINE_DISPATCH_KEYS if key in engines}
            if dispatch:
                runtime["engines"] = dispatch
        phases = data.get("phases")
        build = phases.get("build") if isinstance(phases, dict) else None
        if isinstance(build, dict) and "parallelism" in build:
            # The one key of `[phases]` the worker reads: its lane limit.
            runtime["phases"] = {"build": {"parallelism": EnginePlan.declared_parallelism(data)}}
        if runtime:
            # Validate the same tables with the domain parser before copying them
            # into the project's stored JSON.  A synthetic project name lets this
            # narrow loader validate only the runtime tables; the CLI supplies the
            # real project record separately.
            Config.parse_config({"project": {"name": "runtime-config"}, **runtime})
            # The child-environment tables are the worker's own objects, validated by the
            # parsers the worker builds them with -- so a forbidden declaration (a VIBEY_*
            # name, libpq's PG*, a DSN) is refused here, before anything is stored.
            SubprocessGateRunner.from_config(runtime)
            EngineEnvironmentPolicy.from_config(runtime)
            LoopProfileDeclaration().name_from(runtime)
            GateTimeoutPolicy.from_config(runtime)
        return runtime

    @classmethod
    @functools.cache
    def queue_config(cls) -> QueueConfigLoader:
        from vibey.infrastructure.engine.services.queue_config_loader import QueueConfigLoader

        return QueueConfigLoader()

    """The loader the queue-priority grant is read through. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def environment_config(cls) -> EnvironmentConfigLoader:
        from vibey.infrastructure.engine.services.environment_config_loader import (
            EnvironmentConfigLoader,
        )

        return EnvironmentConfigLoader()

    @classmethod
    @functools.cache
    def engine_dispatch_config(cls) -> EngineDispatchConfigLoader:
        from vibey.infrastructure.engine.services.engine_dispatch_config_loader import (
            EngineDispatchConfigLoader,
        )

        return EngineDispatchConfigLoader()

    @classmethod
    @functools.cache
    def measure_config(cls) -> MeasureConfigLoader:
        from vibey.infrastructure.engine.services.measure_config_loader import MeasureConfigLoader

        return MeasureConfigLoader()
