# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import MutableMapping

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.models.local_engine_switch import LocalEngineSwitch
from vibey.infrastructure.engine.models.local_runner_variables import LocalRunnerVariables
from vibey.infrastructure.engine.services.interfaces.local_engines_interface import (
    LocalEnginesInterface,
)


class LocalEngines(LocalEnginesInterface):
    """The local engines: which are switched on, how each is configured, and where they run.

    Sub-doctrine 8.a makes the sovereign path the preference, and ADR-0038 makes the
    selector act on it. That only works if every place that asks "which local engines
    exist here?" gets one answer, so this module is the one resolver: the composition
    root, `vibey worker`, `vibey work` and `vibey doctor` all read it rather than each
    keeping a copy of the precedence rule (two copies of it is how `doctor` once could
    not see the engine the worker was running).

    - `LocalEngineSettings` answers from the environment first, then the project's
      config: `VIBEY_FEATURE_<KEY>` whenever it is set at all, else `[features] <key>`,
      else the engine's own default -- off for every local engine (ADR-0064); the default
      engine is claudeloop.
    - `LocalEndpointEnvironment` turns the one operator setting, `VIBEY_OLLAMA_URL`, into
      the variables each local engine's own process reads.
    """

    TRUTHY = frozenset({"1", "true", "yes", "on"})

    CLAUDELOOP_LOCAL_PROFILE_ENV = "VIBEY_CLAUDELOOP_LOCAL_PROFILE"

    #: The switch claudeloop-local had before ADR-0137, with its `[features]` key; both are
    #: read only to say they are ignored.
    CLAUDELOOP_LOCAL_SWITCH_ENV = "VIBEY_FEATURE_CLAUDELOOP_LOCAL"

    CLAUDELOOP_LOCAL_SWITCH_KEY = "claudeloop_local"

    CLAUDELOOP_LOCAL_SWITCH_IGNORED = (
        "claudeloop-local is declared-only now (ADR-0137, sub-doctrine 8.b): name it in "
        "[engines].enabled; ignoring VIBEY_FEATURE_CLAUDELOOP_LOCAL and [features] claudeloop_local"
    )

    GPTOSSLOOP_BASE_URL_ENV = "GPTOSSLOOP_BASE_URL"

    GPTOSSLOOP_MODEL_ENV = "GPTOSSLOOP_MODEL"

    QWENLOOP_BASE_URL_ENV = "QWENLOOP_BASE_URL"

    QWENLOOP_MODEL_ENV = "QWENLOOP_MODEL"

    LOCAL_MAX_TURNS_ENV = "VIBEY_LOCAL_MAX_TURNS"

    UNLIMITED = "unlimited"

    UNLIMITED_TURNS = 100_000

    @staticmethod
    def parse_local_max_turns(raw: str) -> int:
        """`unlimited`, or a whole number of turns of at least 1; `ConfigError` otherwise."""
        text = raw.strip().lower()
        if text == LocalEngines.UNLIMITED:
            return LocalEngines.UNLIMITED_TURNS
        try:
            turns = int(text)
        except ValueError:
            turns = 0
        if turns < 1:
            raise ConfigError(
                LocalEngines.LOCAL_MAX_TURNS_ENV,
                f"must be a whole number of turns or '{LocalEngines.UNLIMITED}', got {raw!r}",
            )
        return turns

    @staticmethod
    def apply_local_max_turns(value: str, environ: MutableMapping[str, str]) -> None:
        """Checks `value` and sets `VIBEY_LOCAL_MAX_TURNS` to it: what `--local-max-turns` does."""
        LocalEngines.parse_local_max_turns(value)
        environ[LocalEngines.LOCAL_MAX_TURNS_ENV] = value.strip()

    RUNNER_VARIABLES: dict[EngineId, LocalRunnerVariables] = {
        EngineId.GPTOSSLOOP: LocalRunnerVariables(GPTOSSLOOP_BASE_URL_ENV, GPTOSSLOOP_MODEL_ENV),
        EngineId.QWENLOOP: LocalRunnerVariables(QWENLOOP_BASE_URL_ENV, QWENLOOP_MODEL_ENV),
    }

    HANDED_A_MODEL = frozenset({EngineId.GPTOSSLOOP})

    LOCAL_ENGINE_SWITCHES: tuple[LocalEngineSwitch, ...] = tuple(
        LocalEngineSwitch(EngineId(engine), key, engine in Config.LOCAL_ENGINES_ON_BY_DEFAULT)
        for engine, key in Config.LOCAL_ENGINE_FEATURES.items()
    )

    QWENLOOP_SWITCH_NOTICE = (
        "qwenloop is switched on, and since ADR-0064 it runs a Qwen model (qwen3:14b unless "
        "QWENLOOP_MODEL names another). The gpt-oss engine qwenloop used to be is gptossloop, "
        "switched on by its own feature: drop VIBEY_FEATURE_QWENLOOP / [features] qwenloop unless you want "
        "Qwen as well."
    )
