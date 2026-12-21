# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Mapping
from typing import Any

from vibey.domain.engine.services.engine_dispatch_config import EngineDispatchConfig
from vibey.infrastructure.engine.services.interfaces.engine_dispatch_config_loader_interface import (
    EngineDispatchConfigLoaderInterface,
)


class EngineDispatchConfigLoader(EngineDispatchConfigLoaderInterface):
    """`[engines]`'s dispatch keys as a worker runs them (ADR-0079): the project's stored
    config, with `VIBEY_ENGINES_*` overlaid -- and only those, so an unrelated malformed
    variable never stops a worker selecting an engine. A stored `engines` that is a list
    (the Kubernetes resource's allow-list) declares no dispatch keys; the environment still
    may."""

    def load(
        self, stored: Mapping[str, object], environ: Mapping[str, str] = os.environ
    ) -> EngineDispatchConfig:
        from vibey.infrastructure.engine.services.config_loader import ConfigLoader

        engines = stored.get("engines")
        data: dict[str, Any] = {"engines": dict(engines) if isinstance(engines, Mapping) else {}}
        ConfigLoader.apply_env_overrides(
            data, environ, variables=ConfigLoader._ENGINE_DISPATCH_ENV_VARS
        )
        return EngineDispatchConfig.from_data(data)
