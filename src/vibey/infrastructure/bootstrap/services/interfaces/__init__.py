# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""
Service interfaces for Azure bootstrap library.

This module contains interface definitions for bootstrap services.
"""

from vibey.infrastructure.bootstrap.services.interfaces.application_bootstrap_interface import (
    ApplicationBootstrapInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_logger_interface import (
    BootstrapLoggerInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
    TelemetryManagerInterface,
)

__all__ = [
    "ApplicationBootstrapInterface",
    "BootstrapLoggerInterface",
    "TelemetryManagerInterface",
]
