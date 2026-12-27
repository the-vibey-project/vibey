# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import logging
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.claudeloop_local_descriptors_interface import (
    ClaudeloopLocalDescriptorsInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_endpoint_environment_interface import (
    LocalEndpointEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_engine_settings_interface import (
    LocalEngineSettingsInterface,
)
from vibey.infrastructure.engine.services.local_engines import LocalEngines
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter


class LocalEngineSettings(LocalEngineSettingsInterface):
    """Which local engines run for one project, and how each is configured.

    Declared by `interfaces/local_engines_interface.py`. `config` is the project's
    configuration as a plain mapping: the stored project record for the worker and
    `vibey work`, the parsed `./vibey.toml` for `vibey doctor`.

    A sovereign engine is switched on by its feature. claudeloop-local is paid-side and has no
    switch: it runs only when the project declares it (ADR-0137, sub-doctrine 8.b).
    """

    _LOG = logging.getLogger(__name__)

    def __init__(
        self,
        *,
        environ: Mapping[str, str],
        config: Mapping[str, object],
        descriptors: ClaudeloopLocalDescriptorsInterface | None = None,
        routing_overlay: Mapping[str, str] | None = None,
    ) -> None:
        self._environ = environ
        self._config = config
        self._routing_overlay = dict(routing_overlay or {})
        self._descriptors = descriptors if descriptors is not None else ClaudeloopLocalDescriptors()
        self._switches = {switch.engine_id: switch for switch in LocalEngines.LOCAL_ENGINE_SWITCHES}
        self._ignored_switch_reported = False

    @classmethod
    def from_toml(cls, path: Path, *, environ: Mapping[str, str]) -> "LocalEngineSettings":
        """The settings `vibey doctor` reads: a missing or malformed file is an empty
        config, so a broken `vibey.toml` reports every switch off rather than crashing a
        health check -- and the environment still decides, as everywhere else."""
        try:
            data: Mapping[str, object] = Config.parse_toml_string(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        return cls(environ=environ, config=data)

    def switch_for(self, engine_id: EngineId) -> str | None:
        """The variable that switches `engine_id` on, or None for an engine with no switch."""
        switch = self._switches.get(engine_id)
        return None if switch is None else switch.env_var

    def on_by_default(self, engine_id: EngineId) -> bool:
        """Whether `engine_id` is on when neither its variable nor `[features]` sets it."""
        switch = self._switches.get(engine_id)
        return switch is not None and switch.on_by_default

    def enabled(self, engine_id: EngineId) -> bool:
        if engine_id is EngineId.CLAUDELOOP_LOCAL:
            self._report_ignored_switch()
            return self._declared(engine_id)
        switch = self._switches.get(engine_id)
        if switch is None:
            return False
        override = self._environ.get(switch.env_var)
        if override is not None:
            return override.strip().lower() in LocalEngines.TRUTHY
        features = self._config.get("features")
        value = features.get(switch.feature_key) if isinstance(features, Mapping) else None
        # Only a boolean decides; anything else leaves the engine at its default, as an
        # absent key does. An on-by-default engine is switched off only by saying so.
        return value if isinstance(value, bool) else switch.on_by_default

    @property
    def notices(self) -> tuple[str, ...]:
        """What the operator should hear about how their switches now read (ADR-0064)."""
        return (LocalEngines.QWENLOOP_SWITCH_NOTICE,) if self.enabled(EngineId.QWENLOOP) else ()

    @property
    def enabled_engines(self) -> tuple[EngineId, ...]:
        switched = tuple(
            s.engine_id for s in LocalEngines.LOCAL_ENGINE_SWITCHES if self.enabled(s.engine_id)
        )
        # claudeloop-local has no switch: it runs when the project declares it (ADR-0137).
        if self.enabled(EngineId.CLAUDELOOP_LOCAL):
            return (*switched, EngineId.CLAUDELOOP_LOCAL)
        return switched

    def _declared(self, engine_id: EngineId) -> bool:
        """Whether the project's config names `engine_id`: `[engines].enabled` from
        vibey.toml, or the VibeyProject CR's `engines` list. Any other shape, a bare string
        included, declares nothing."""
        engines = self._config.get("engines")
        listed = engines.get("enabled") if isinstance(engines, Mapping) else engines
        return isinstance(listed, list | tuple) and engine_id.value in listed

    def _report_ignored_switch(self) -> None:
        """Once per instance: what used to switch claudeloop-local on is ignored, and an
        operator who still sets it is told rather than left to wonder (12.e)."""
        if self._ignored_switch_reported:
            return
        features = self._config.get("features")
        if LocalEngines.CLAUDELOOP_LOCAL_SWITCH_ENV not in self._environ and not (
            isinstance(features, Mapping) and LocalEngines.CLAUDELOOP_LOCAL_SWITCH_KEY in features
        ):
            return
        self._ignored_switch_reported = True
        self._LOG.warning(LocalEngines.CLAUDELOOP_LOCAL_SWITCH_IGNORED)

    @property
    def any_enabled(self) -> bool:
        return bool(self.enabled_engines)

    @property
    def max_turns(self) -> int | None:
        """`VIBEY_LOCAL_MAX_TURNS` as a turn count, or None when it is unset.

        A turn limit is a cost control, and a local model costs nothing per turn: a small
        model that needs many tool calls to read a repository fails at 16 for a reason that
        is the limit's, not the work's."""
        raw = (self._environ.get(LocalEngines.LOCAL_MAX_TURNS_ENV) or "").strip()
        return LocalEngines.parse_local_max_turns(raw) if raw else None

    @property
    def claudeloop_local(self) -> ClaudeloopLocalConfig:
        """`[engines.claudeloop_local]`, validated, with the profile's environment override.

        The worker's project record may carry `engines` as the operator's allow-list (a
        list, from the Kubernetes CR); only a table can configure an engine, so any other
        shape is read as "not configured" rather than refused.
        """
        engines = self._config.get("engines")
        raw = engines.get("claudeloop_local") if isinstance(engines, Mapping) else None
        if raw is not None and not isinstance(raw, Mapping):
            raise ConfigError("engines.claudeloop_local", "must be a table")
        table = dict(raw) if raw is not None else {}
        parsed = ClaudeloopLocalConfig.from_table(table, "engines.claudeloop_local")
        profile = (self._environ.get(LocalEngines.CLAUDELOOP_LOCAL_PROFILE_ENV) or "").strip()
        return replace(parsed, profile=profile) if profile else parsed

    def descriptor(self, engine_id: EngineId) -> EngineDescriptor:
        """The descriptor this project runs `engine_id` with: claudeloop-local is built
        from its configured profile, every other engine is its static descriptor."""
        if engine_id is EngineId.CLAUDELOOP_LOCAL:
            checked_132: EngineDescriptor = self._descriptors.build(self.claudeloop_local)
            return checked_132
        descriptor = ClaudeloopLocalDescriptors.by_engine_id()[engine_id]
        turns = self.max_turns
        if turns is None or engine_id not in LocalEngines.RUNNER_VARIABLES:
            typed: EngineDescriptor = descriptor
            return typed
        scaled: EngineDescriptor = replace(
            descriptor,
            effort_projection={
                effort: self._with_turns(invocation, turns)
                for effort, invocation in descriptor.effort_projection.items()
            },
        )
        return scaled

    @staticmethod
    def _with_turns(invocation: EngineInvocation, turns: int) -> EngineInvocation:
        """The invocation with its `--max-turns` replaced. ULTRA has none (the runner's own
        limit, with the adapter re-invoking it pass after pass) and stays as it is."""
        return (
            replace(invocation, argv=("--max-turns", str(turns))) if invocation.argv else invocation
        )

    def descriptors(self) -> tuple[EngineDescriptor, ...]:
        return tuple(self.descriptor(engine_id) for engine_id in self.enabled_engines)

    def adapter(
        self, engine_id: EngineId, endpoint: LocalEndpointEnvironmentInterface
    ) -> EngineAdapterInterface:
        return LoopProcessAdapter(
            descriptor=self.descriptor(engine_id),
            env_overlay=endpoint.overlay_for(engine_id),
            routing_overlay=self._routing_overlay,
        )

    def adapters(
        self, endpoint: LocalEndpointEnvironmentInterface
    ) -> dict[EngineId, EngineAdapterInterface]:
        """An adapter for every local engine switched on, each with its endpoint overlay."""
        return {engine_id: self.adapter(engine_id, endpoint) for engine_id in self.enabled_engines}
