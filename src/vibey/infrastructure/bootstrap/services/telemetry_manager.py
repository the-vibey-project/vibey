# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import importlib
import logging
import os
from collections.abc import Callable
from typing import Any, ClassVar

from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_interface import (
    EnhancedConfigRepositoryInterface,
)
from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger
from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
    TelemetryManagerInterface,
)
from vibey.infrastructure.bootstrap.services.services_extra_fields_formatter import (
    ServicesExtraFieldsFormatter,
)


class TelemetryManager(TelemetryManagerInterface):
    """Manages Application Insights telemetry and structured logging"""

    # Per process, not per manager: every manager a process builds would otherwise say
    # the same thing again.
    _LOG = logging.getLogger(__name__)

    try:
        # Resolved by name: a class body cannot hold a `from ... import` that type checkers accept.
        configure_azure_monitor = importlib.import_module(
            "azure.monitor.opentelemetry"
        ).configure_azure_monitor
        trace = importlib.import_module("opentelemetry").trace

        TELEMETRY_AVAILABLE = True
    except ImportError:
        TELEMETRY_AVAILABLE = False
        # An optional extra nobody installed is not a fault, so this is debug-level. The
        # warning belongs to the case where telemetry was ASKED for and cannot be had, and
        # `TelemetryManager.configure` gives it then, once.
        _LOG.debug(
            "Azure Monitor OpenTelemetry not available (the vibey-engine[azure] extra); "
            "using basic logging"
        )

    AZURE_FUNCTIONS_INSTRUMENTOR_AVAILABLE = False

    AzureFunctionsInstrumentor = None

    try:
        AzureFunctionsInstrumentor = importlib.import_module(
            "opentelemetry.instrumentation.azure_functions"
        ).AzureFunctionsInstrumentor
        AZURE_FUNCTIONS_INSTRUMENTOR_AVAILABLE = True
    except ImportError:
        pass  # Azure Functions instrumentation not available - this is optional

    _missing_package_warned: ClassVar[bool] = False

    def __init__(
        self,
        *,
        telemetry_available: bool | None = None,
        configure_monitor: Callable[..., Any] | None = None,
        trace_api: Any = None,
        functions_instrumentor: Callable[[], Any] | None = None,
    ) -> None:
        """Each argument stands in for what the optional Azure packages would provide;
        left out, the class's own import results are used."""
        self._telemetry_available = telemetry_available
        self._configure_monitor = configure_monitor
        self._trace_api = trace_api
        self._functions_instrumentor = functions_instrumentor
        self.tracer: Any = None
        self._configured = False

    def configure(
        self, connection_string: str | None = None, allow_reconfigure: bool = False
    ) -> bool:
        """
        Configure Application Insights telemetry with support for bootstrap flow reconfiguration

        Args:
            connection_string: App Insights connection string
            allow_reconfigure: If True, allows reconfiguration even if already configured
        """
        if self._configured and not allow_reconfigure:
            return True

        try:
            # Get connection string from environment or parameter
            app_insights_connection_string = connection_string or os.environ.get(
                "APPLICATIONINSIGHTS_CONNECTION_STRING"
            )

            if not app_insights_connection_string:
                # Telemetry was not configured, so basic logging is what was asked for.
                TelemetryManager._LOG.debug(
                    "Application Insights connection string not found. Using basic logging."
                )
                self._configure_logging()
                self._configured = True
                return True

            if not self._available():
                self._warn_missing_package_once()
                self._configure_logging()
                self._configured = True
                return True

            # Configure Azure Monitor
            (self._configure_monitor or TelemetryManager.configure_azure_monitor)(
                connection_string=app_insights_connection_string,
                enable_live_metrics=True,
            )

            # Instrument Azure Functions (if available)
            instrumentor = self._functions_instrumentor
            if instrumentor is None and TelemetryManager.AZURE_FUNCTIONS_INSTRUMENTOR_AVAILABLE:
                instrumentor = TelemetryManager.AzureFunctionsInstrumentor
            if instrumentor:
                instrumentor().instrument()

            # Get tracer
            trace_api = self._trace_api or TelemetryManager.trace
            self.tracer = trace_api.get_tracer(__name__)

            # Configure structured logging
            self._configure_logging()

            self._configured = True
            logging.info("Application Insights telemetry configured successfully")
            return True

        except Exception as e:
            logging.error(f"Failed to configure Application Insights: {str(e)}")
            # Fallback to basic logging
            self._configure_logging()
            self._configured = True
            return True

    def _available(self) -> bool:
        if self._telemetry_available is None:
            return TelemetryManager.TELEMETRY_AVAILABLE
        return self._telemetry_available

    @classmethod
    def _warn_missing_package_once(cls) -> None:
        """Telemetry is configured but its package is absent: said once per process."""
        if cls._missing_package_warned:
            return
        cls._missing_package_warned = True
        TelemetryManager._LOG.warning(
            "An Application Insights connection string is configured, but Azure Monitor "
            "OpenTelemetry is not installed (the vibey-engine[azure] extra). No telemetry "
            "will be sent; using basic logging."
        )

    def try_upgrade_from_config(self, config_repository: EnhancedConfigRepositoryInterface) -> bool:
        """
        Attempt to upgrade from basic logging to App Insights after config is loaded

        This method is called after configuration loading to check if an App Insights
        connection string is now available from App Config/Key Vault that wasn't
        available during initial bootstrap.

        Args:
            config_repository: Enhanced config repository to check for connection string

        Returns:
            True if upgrade was attempted (success or failure), False if no upgrade needed
        """
        # Don't upgrade if already using App Insights
        if self.tracer is not None:
            logging.debug("Already using Application Insights, no upgrade needed")
            return False

        # Check if connection string is now available from config
        # First try get_value() which checks env vars, cache, App Config, then Key Vault fallback
        # If not found, try get_secret_value() for direct Key Vault access
        try:
            app_insights_connection_string = config_repository.get_value(
                "APPLICATIONINSIGHTS_CONNECTION_STRING"
            )

            # If not found via get_value, try direct Key Vault access as last resort
            if not app_insights_connection_string:
                app_insights_connection_string = config_repository.get_secret_value(
                    "APPLICATIONINSIGHTS_CONNECTION_STRING"
                )

            if app_insights_connection_string:
                logging.info(
                    "Found Application Insights connection string in config, upgrading from basic logging"
                )

                # Reconfigure with the new connection string
                success = self.configure(
                    connection_string=app_insights_connection_string, allow_reconfigure=True
                )

                if success and self.tracer:
                    logging.info("Successfully upgraded to Application Insights telemetry")
                    return True
                else:
                    logging.warning(
                        "Failed to upgrade to Application Insights, continuing with basic logging"
                    )
                    return True
            else:
                logging.debug("No Application Insights connection string found in config")
                return False

        except Exception as e:
            logging.warning(f"Error checking for Application Insights upgrade: {str(e)}")
            return False

    def _configure_logging(self) -> None:
        """Configure structured logging format, transitioning from bootstrap if needed"""
        # Enhanced formatter for production logging with extra fields support
        formatter = ServicesExtraFieldsFormatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s - %(pathname)s:%(lineno)d"
        )

        # Configure root logger
        root_logger = logging.getLogger()

        # Ensure log level respects LOG_LEVEL env var
        log_level_str = os.environ.get("LOG_LEVEL", "INFO")
        numeric_level = getattr(logging, log_level_str.upper(), None)
        if isinstance(numeric_level, int):
            root_logger.setLevel(numeric_level)

        # Transition from bootstrap logging
        if BootstrapLogger.is_bootstrap_configured():
            logging.info("Transitioning from bootstrap to full telemetry logging")

        if root_logger.handlers:
            for handler in root_logger.handlers:
                handler.setFormatter(formatter)

        # Log the transition
        if BootstrapLogger.is_bootstrap_configured():
            if self.tracer is not None:
                logging.info(
                    "Successfully transitioned to full telemetry logging with App Insights"
                )
            else:
                logging.info(
                    "Successfully transitioned to structured logging (App Insights not available)"
                )

    def get_tracer(self) -> Any:
        """Get the configured tracer"""
        return self.tracer

    def create_span(self, name: str, attributes: dict[str, Any] | None = None) -> Any:
        """Create a new trace span"""
        # Check if telemetry is available and tracer is configured
        has_tracer = bool(getattr(self, "tracer", None))
        if self._available() and has_tracer and self.tracer is not None:
            return self.tracer.start_span(name, attributes=attributes)
        return None

    def log_email_processing_start(
        self, message_id: str | None = None, user_email: str | None = None
    ) -> None:
        """Log email processing start with structured data"""
        log_data = {
            "event": "email_processing_start",
            "message_id": message_id,
            "user_email": user_email,
            "operation": "read_email",
        }
        logging.info("Email processing started", extra=log_data)

    def log_email_processing_success(
        self, message_id: str, user_email: str, processing_time_ms: int
    ) -> None:
        """Log successful email processing"""
        log_data = {
            "event": "email_processing_success",
            "message_id": message_id,
            "user_email": user_email,
            "processing_time_ms": processing_time_ms,
            "operation": "read_email",
        }
        logging.info("Email processing completed successfully", extra=log_data)

    def log_email_processing_error(
        self, error: str, message_id: str | None = None, user_email: str | None = None
    ) -> None:
        """Log email processing error"""
        log_data = {
            "event": "email_processing_error",
            "error": error,
            "message_id": message_id,
            "user_email": user_email,
            "operation": "read_email",
        }
        logging.error("Email processing failed", extra=log_data)

    def log_queue_message_received(self, queue_name: str, message_id: str) -> None:
        """Log queue message processing"""
        log_data = {
            "event": "queue_message_received",
            "queue_name": queue_name,
            "message_id": message_id,
            "operation": "queue_processing",
        }
        logging.info("Queue message received", extra=log_data)

    def log_storage_operation(
        self, operation: str, container: str, blob_name: str, success: bool
    ) -> None:
        """Log storage operations"""
        log_data = {
            "event": "storage_operation",
            "operation": operation,
            "container": container,
            "blob_name": blob_name,
            "success": success,
        }
        level = logging.INFO if success else logging.ERROR
        logging.log(level, f"Storage operation: {operation}", extra=log_data)

    @classmethod
    @functools.cache
    def telemetry_manager_instance(cls) -> TelemetryManager:
        return TelemetryManager()
