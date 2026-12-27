# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Builtins` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
        TelemetryManagerInterface,
    )


@runtime_checkable
class BuiltinsInterface(Protocol):
    @staticmethod
    def make_console_handler() -> logging.Handler:
        """Console transport — the same stack ``configure_logging()`` installs."""
        ...

    @staticmethod
    def make_app_insights_handler(
        telemetry_manager: TelemetryManagerInterface | None = None,
        available: bool | None = None,
    ) -> logging.Handler | None:
        """App Insights transport — delegates to the v1 ``TelemetryManager``."""
        ...
