# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.environment_config_loader_interface import (
    EnvironmentConfigLoaderInterface,
)


class EnvironmentConfigLoader(EnvironmentConfigLoaderInterface):
    """What the environment alone declares, for a process with no vibey.toml.

    In a cluster the chart renders every operational endpoint into the worker's
    environment and puts no vibey.toml in its working directory (`/work`, the worktrees
    volume). `build_app` reads the environment overlay only through a vibey.toml, so the
    bus and the reaper's thresholds were never composed there (ADR-0056). This reads the
    same overlay on its own, under a placeholder project name nothing else sees.
    """

    PLACEHOLDER_PROJECT: Final = "environment"

    def load(self, environ: Mapping[str, str] = os.environ) -> VibeyConfig:
        from vibey.infrastructure.engine.services.config_loader import ConfigLoader

        data = ConfigLoader.apply_env_overrides(
            {"project": {"name": self.PLACEHOLDER_PROJECT}}, environ
        )
        return Config.parse_config(data)
