# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging as _stdlib_logging
import os as _os
from collections.abc import Callable
from typing import Any

from vibey.bootstrap.bootstrap.services.interfaces.package_facade_interface import (
    PackageFacadeInterface,
)


class PackageFacade(PackageFacadeInterface):
    """
    vibey-bootstrap (formerly azure-bootstrap)

    A production-ready Azure bootstrap library that handles application initialization
    for Azure Functions, including App Configuration, Key Vault, and App Insights integration.

    This library solves the circular dependency between logging and configuration by:
    1. Starting with basic console logging
    2. Loading configuration from Azure App Configuration + Key Vault
    3. Upgrading to App Insights telemetry when available
    4. Loading all configs to os.environ for transparent access

    Quick Start:
        from vibey_bootstrap import initialize_application, get_bootstrap_logger

        # Get logger that works immediately
        logger = get_bootstrap_logger(__name__)

        # Bootstrap the application (App Config + Key Vault + App Insights)
        config_repo = initialize_application()

        # Now all configs are in os.environ
        db_host = os.getenv("DATABASE_HOST")

    For detailed usage, see: https://github.com/the-vibey-project/vibey-bootstrap
    """

    __author__ = "Adam Matthew Steinberger"

    __license__ = "MIT"

    @staticmethod
    def refresh_setting(*names: str, last_repo: Callable[[], Any] | None = None) -> None:
        """Re-read named settings from the cached App Configuration repo and
        write their values into ``os.environ``.

        Net-new in v2. Designed to be called from a recurring job (see
        ``vibey.infrastructure.bootstrap.services.config_refresh.ConfigRefresh.refresh_log_flags``) so ops can flip a
        setting in App Configuration and see it take effect within seconds
        without redeploying.

        No-ops with a DEBUG log when ``initialize_application()`` has not yet
        run. Best-effort — never raises.
        """
        if not names:
            return
        logger = _stdlib_logging.getLogger(__name__)
        try:
            from vibey.infrastructure.bootstrap.services.application_bootstrap import (
                ApplicationBootstrap,
            )
        except Exception:
            logger.debug("refresh_setting: bootstrap module unavailable")
            return
        repo = (last_repo or ApplicationBootstrap.get_last_initialized_repo)()
        if repo is None:
            logger.debug("refresh_setting: no cached repo (initialize_application not called)")
            return
        for name in names:
            if not isinstance(name, str) or not name:
                continue
            try:
                value = repo.get_value(name)
            except Exception as exc:
                logger.warning("refresh_setting: failed to read %s: %s", name, exc)
                continue
            if value is None:
                continue
            _os.environ[name] = str(value)
