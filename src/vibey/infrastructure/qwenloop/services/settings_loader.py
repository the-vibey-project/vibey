# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a runner's settings come from: a TOML file, the environment, and flags.

Each engine this package carries reads its own (ADR-0064): `gptossloop` reads
`GPTOSSLOOP_*` and `<user config dir>/gptossloop/config.toml`, `qwenloop` reads
`QWENLOOP_*` and `<user config dir>/qwenloop/config.toml`. Naming a model for one never
changes the model the other runs.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from platformdirs import user_config_path

from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.runner_identity import RunnerIdentity
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.domain.qwenloop.services.interfaces.qwen_config_parser_interface import (
    QwenConfigParserInterface,
)
from vibey.domain.qwenloop.services.qwen_config_parser import QwenConfigParser
from vibey.infrastructure.qwenloop.services.interfaces.settings_loader_interface import (
    SettingsLoaderInterface,
)


class SettingsLoader(SettingsLoaderInterface):
    """Layers settings in precedence order: config file, then environment, then flags.

    A missing default config file is an empty layer, so the runner runs with no file at
    all. A file named by `<PREFIX>_CONFIG` that does not exist, or any file that does not
    parse, is an error: an operator who pointed at a file meant it to be read.
    """

    ENV_CONFIG = ConfigSupport.qwenloop().env_config

    ENV_BASE_URL = ConfigSupport.qwenloop().env_base_url

    ENV_MODEL = ConfigSupport.qwenloop().env_model

    ENV_API_KEY = ConfigSupport.qwenloop().env_api_key

    ENV_SHELL_TIMEOUT = ConfigSupport.qwenloop().env_shell_timeout

    def __init__(
        self,
        environ: Mapping[str, str],
        *,
        identity: RunnerIdentity = ConfigSupport.qwenloop(),
        parser: QwenConfigParserInterface | None = None,
        default_path: Path | None = None,
    ) -> None:
        self._environ = environ
        self._identity = identity
        self._parser = parser or QwenConfigParser(default_model=identity.default_model)
        self._default_path = default_path or user_config_path(identity.name) / "config.toml"

    @property
    def environment_keys(self) -> Mapping[str, str]:
        """Each environment variable this engine reads, and the setting it fills."""
        return {
            self._identity.env_base_url: "base_url",
            self._identity.env_model: "model",
            self._identity.env_model_by_memory: "model_by_memory",
            self._identity.env_shell_timeout: "shell_timeout_seconds",
        }

    @property
    def path(self) -> Path:
        configured = self._environ.get(self._identity.env_config, "").strip()
        return Path(configured).expanduser() if configured else self._default_path

    @property
    def api_key(self) -> str:
        return self._environ.get(self._identity.env_api_key, "").strip()

    def load(self, overrides: Mapping[str, object | None] | None = None) -> QwenConfig:
        layered: dict[str, Any] = self._file_layer()
        for variable, key in self.environment_keys.items():
            value = self._environ.get(variable, "").strip()
            if value:
                layered[key] = value
        for key, override in (overrides or {}).items():
            if override is not None:
                layered[key] = override
        return self._parser.parse(layered)

    def _file_layer(self) -> dict[str, Any]:
        path = self.path
        if not path.exists():
            if self._environ.get(self._identity.env_config, "").strip():
                raise ValueError(f"{self._identity.env_config} names {path}, which does not exist")
            return {}
        try:
            with path.open("rb") as stream:
                return tomllib.load(stream)
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"{path} is not valid TOML: {exc}") from exc
