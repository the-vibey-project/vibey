# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import logging
import os

from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_logger_interface import (
    BootstrapLoggerInterface,
)


class BootstrapLogger(BootstrapLoggerInterface):
    """
    Bootstrap logging manager that provides safe logging before full configuration.

    This class handles the chicken-and-egg problem where:
    1. Configuration loading needs logging
    2. Logging (App Insights) needs configuration

    Solution: Start with basic logging, then upgrade to full telemetry later.
    """

    _configured = False
    _basic_formatter = None

    @classmethod
    def configure_bootstrap_logging(cls, level: str | None = None) -> None:
        """
        Configure basic logging that works before full configuration is loaded.

        This provides immediate, safe logging during application bootstrap.
        Later, telemetry_manager.configure() will enhance it with App Insights.

        Args:
            level: Logging level (DEBUG, INFO, WARNING, ERROR). If not provided,
                   reads from LOG_LEVEL environment variable, defaulting to INFO.
        """
        from vibey.infrastructure.bootstrap.services.services_extra_fields_formatter import (
            ServicesExtraFieldsFormatter,
        )

        if cls._configured:
            return

        # Determine logging level: parameter > env var > default (INFO)
        if level is None:
            level = os.environ.get("LOG_LEVEL", "INFO")

        # Validate the level - default to INFO if invalid
        numeric_level = getattr(logging, level.upper(), None)
        if not isinstance(numeric_level, int):
            numeric_level = logging.INFO
            level = "INFO"

        # Set up basic formatter for bootstrap phase with extra fields support
        formatter = ServicesExtraFieldsFormatter(
            "%(asctime)s - [BOOTSTRAP] - %(name)s - %(levelname)s - %(message)s"
        )
        cls._basic_formatter = formatter

        # Configure root logger with basic settings
        root_logger = logging.getLogger()
        root_logger.setLevel(numeric_level)

        # Ensure we have at least one handler
        if not root_logger.handlers:
            stream_handler = logging.StreamHandler()
            stream_handler.setFormatter(formatter)
            root_logger.addHandler(stream_handler)
        else:
            # Update existing handlers with bootstrap formatter
            for handler in root_logger.handlers:
                if hasattr(handler, "setFormatter"):
                    handler.setFormatter(formatter)

        cls._configured = True

        # Log bootstrap completion
        bootstrap_logger = logging.getLogger(__name__)
        bootstrap_logger.info(
            "Bootstrap logging configured successfully",
            extra={"phase": "bootstrap", "level": level, "handlers": len(root_logger.handlers)},
        )

    @classmethod
    def is_bootstrap_configured(cls) -> bool:
        """Check if bootstrap logging is configured."""
        return cls._configured

    @classmethod
    def create_logger(cls, name: str) -> logging.Logger:
        """
        Create a logger with bootstrap configuration if not already done.

        Args:
            name: Logger name (typically __name__)

        Returns:
            Configured logger ready for use
        """
        if not cls._configured:
            cls.configure_bootstrap_logging()

        return logging.getLogger(name)
