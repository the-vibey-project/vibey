# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import logging
import os
from collections.abc import Mapping
from pathlib import Path

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.interfaces.startup_config_resolver_interface import (
    StartupConfigResolverInterface,
)


class StartupConfigResolver(StartupConfigResolverInterface):
    """What `build_app` reads its surfaces from: `./vibey.toml` when there is one, else the
    environment, else nothing (every surface stays in memory). Startup is never blocked, but
    a file or a variable that cannot be used is said once."""

    def __init__(
        self,
        *,
        environ: Mapping[str, str] = os.environ,
        log: logging.Logger | None = None,
    ) -> None:
        self._environ = environ
        self._log = (
            log
            if log is not None
            else logging.getLogger("vibey.bootstrap.engine.services.bootstrap_support")
        )
        self._skipped_file = False

    @property
    def skipped_file(self) -> bool:
        """True when the last `resolve` found a `vibey.toml` it could not use."""
        return self._skipped_file

    def resolve(self, cwd: Path) -> VibeyConfig | None:
        self._skipped_file = False
        path = cwd / "vibey.toml"
        if path.is_file():
            try:
                return ConfigLoader.load_config_from_path(path, self._environ)
            except (OSError, ValueError, ConfigError) as error:
                self._skipped_file = True
                self._log.warning(
                    "%s cannot supply startup settings (%s): reading those from the environment "
                    "instead. A project's own tables, such as [gates], are still read by "
                    "`vibey new`",
                    path,
                    error,
                )
        try:
            return ConfigLoader.load_config_from_environment(self._environ)
        except (ValueError, ConfigError) as error:
            self._log.warning(
                "the environment's configuration could not be used (%s); every surface stays "
                "in memory",
                error,
            )
            return None
