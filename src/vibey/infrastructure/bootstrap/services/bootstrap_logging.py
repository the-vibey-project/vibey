# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import os

from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_logging_interface import (
    BootstrapLoggingInterface,
)


class BootstrapLogging(BootstrapLoggingInterface):
    """
    Bootstrap logging configuration for handling initialization before full telemetry setup.

    This module provides safe logging functionality that works during the application
    bootstrap phase, before configuration is fully loaded and App Insights is configured.
    It ensures logging works immediately and transitions smoothly to full telemetry.
    """

    _STANDARD_LOG_RECORD_ATTRS = {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }

    @staticmethod
    def ensure_bootstrap_logging() -> None:
        """
        Ensure bootstrap logging is configured.

        This is a convenience function that can be called safely multiple times.
        Call this early in your application startup before doing any logging.
        """
        from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger

        BootstrapLogger.configure_bootstrap_logging()

    @staticmethod
    def get_bootstrap_logger(name: str) -> logging.Logger:
        """
        Get a logger that works during bootstrap phase.

        Args:
            name: Logger name (typically __name__)

        Returns:
            Logger configured for bootstrap use

        Example:
            from src.infrastructure.bootstrap_logging import get_bootstrap_logger

            logger = get_bootstrap_logger(__name__)
            logger.info("This works before full telemetry setup!")
        """
        from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger

        return BootstrapLogger.create_logger(name)

    if os.environ.get("FUNCTIONS_WORKER_RUNTIME"):
        ensure_bootstrap_logging()
