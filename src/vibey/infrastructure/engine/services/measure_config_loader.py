# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.infrastructure.engine.services.interfaces.measure_config_loader_interface import (
    MeasureConfigLoaderInterface,
)


class MeasureConfigLoader(MeasureConfigLoaderInterface):
    """`[measure]` as a sampler reads it: the file when there is one, then `VIBEY_MEASURE_*`
    -- and only those, so an unrelated malformed variable never stops a sampler. A cluster
    renders no file, so the environment alone works."""

    def load(self, path: Path, environ: Mapping[str, str] = os.environ) -> MeasureConfig:
        from vibey.infrastructure.engine.services.config_loader import ConfigLoader

        data: dict[str, Any] = {}
        if path.is_file():
            data = Config.parse_toml_string(path.read_text())
        ConfigLoader.apply_env_overrides(data, environ, variables=ConfigLoader._MEASURE_ENV_VARS)
        return MeasureConfig.from_data(data)
