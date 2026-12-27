# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.extra_fields_formatter import ExtraFieldsFormatter
from vibey.infrastructure.bootstrap.services.interfaces.builtins_interface import BuiltinsInterface

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
        TelemetryManagerInterface,
    )


class Builtins(BuiltinsInterface):
    """Built-in transport factories: console, App Insights, and five optional sinks.

    Registered into the transport registry at import time. Each factory returns a
    ``logging.Handler`` (or ``None`` to signal "transport unavailable", a soft
    no-op the registry treats as not-enabled).
    """

    _CONSOLE_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

    @staticmethod
    def make_console_handler() -> logging.Handler:
        """Console transport — the same stack ``configure_logging()`` installs.

        Use the console transport as an *alternative* to ``configure_logging()``'s
        handler. Enabling both produces two console handlers (duplicate lines).
        """
        handler = logging.StreamHandler()
        handler.setFormatter(ExtraFieldsFormatter(Builtins._CONSOLE_FORMAT))
        handler.addFilter(CorrelationFilter())
        return handler

    @staticmethod
    def make_app_insights_handler(
        telemetry_manager: TelemetryManagerInterface | None = None,
        available: bool | None = None,
    ) -> logging.Handler | None:
        """App Insights transport — delegates to the v1 ``TelemetryManager``.

        ``configure_azure_monitor()`` attaches its own OpenTelemetry ``LoggingHandler``
        to the root logger. We reuse that machinery (no duplication) and return the
        attached handler so the registry can later *detach* it on disable.

        Returns ``None`` when telemetry is unavailable or no connection string is
        configured — i.e. App Insights could not be turned on. Note the limitation:
        disabling only detaches the OpenTelemetry handler from the root logger; it
        does not tear down the underlying exporter started by
        ``configure_azure_monitor()``.
        """
        try:
            from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager
        except Exception:
            return None

        if available is None:
            available = getattr(TelemetryManager, "TELEMETRY_AVAILABLE", False)
        if not available:
            return None

        root = logging.getLogger()
        before = set(root.handlers)
        try:
            manager = telemetry_manager or TelemetryManager.telemetry_manager_instance()
            manager.configure(allow_reconfigure=True)
        except Exception:
            return None

        # configure_azure_monitor attaches its LoggingHandler to root. Locate the
        # newly added handler so the registry owns add/remove from here on.
        added = [h for h in root.handlers if h not in before]
        for handler in added:
            # The registry adds the returned handler itself; remove it here to keep
            # a single attachment owned by the registry.
            root.removeHandler(handler)
        if added:
            return added[-1]

        # No handler was added (already configured, or OTel attaches elsewhere).
        # Nothing for the registry to own — treat as a soft no-op.
        return None

    @staticmethod
    def _register_builtins() -> None:
        from vibey.infrastructure.bootstrap.controllers._counting_file_handler import (
            _CountingFileHandler,
        )
        from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
        from vibey.infrastructure.bootstrap.controllers.blob_handler import BlobHandler
        from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
        from vibey.infrastructure.bootstrap.controllers.no_sql_handler import NoSqlHandler
        from vibey.infrastructure.bootstrap.controllers.sql_handler import SqlHandler
        from vibey.infrastructure.bootstrap.controllers.sumo_logic_handler import SumoLogicHandler
        from vibey.infrastructure.bootstrap.services.panther import Panther
        from vibey.infrastructure.bootstrap.services.transports import Transports

        Transports.register_transport("console", Builtins.make_console_handler, replace=True)
        Transports.register_transport(
            "app_insights", Builtins.make_app_insights_handler, replace=True
        )
        Transports.register_transport(
            "sumo_logic", SumoLogicHandler.make_sumo_logic_handler, replace=True
        )
        Transports.register_transport("panther", Panther.make_panther_handler, replace=True)
        Transports.register_transport("file", _CountingFileHandler.make_file_handler, replace=True)
        Transports.register_transport("blob", BlobHandler.make_blob_handler, replace=True)
        Transports.register_transport("sql", SqlHandler.make_sql_handler, replace=True)
        Transports.register_transport("nosql", NoSqlHandler.make_nosql_handler, replace=True)
        Transports.register_transport("adx", AdxHandler.make_adx_handler, replace=True)
        Transports.register_transport(
            "event_hubs", EventHubsHandler.make_event_hubs_handler, replace=True
        )
