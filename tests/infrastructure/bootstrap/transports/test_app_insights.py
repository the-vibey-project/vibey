# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""App Insights transport: delegation, unavailable no-op, detach-on-disable."""

from __future__ import annotations

import logging

from tests.fakes.application_bootstrap import InMemoryTelemetryManager
from vibey.infrastructure.bootstrap.services.builtins import Builtins
from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager
from vibey.infrastructure.bootstrap.services.transports import Transports


class AttachingTelemetryManager(InMemoryTelemetryManager):
    """`configure` attaches a handler to the root logger, as Azure Monitor does."""

    def __init__(self) -> None:
        super().__init__()
        self.added = logging.NullHandler()

    def configure(
        self, connection_string: str | None = None, allow_reconfigure: bool = False
    ) -> bool:
        logging.getLogger().addHandler(self.added)
        return super().configure(connection_string, allow_reconfigure)


def test_unavailable_telemetry_is_soft_noop() -> None:
    Transports.register_transport(
        "app_insights",
        lambda: Builtins.make_app_insights_handler(available=False),
        replace=True,
    )
    try:
        assert Transports.enable_transport("app_insights") is False
        assert Transports.list_transports()["app_insights"]["enabled"] is False
    finally:
        Transports.register_transport(
            "app_insights", Builtins.make_app_insights_handler, replace=True
        )


def test_delegates_to_telemetry_and_registry_owns_handler() -> None:
    manager = AttachingTelemetryManager()
    Transports.register_transport(
        "app_insights",
        lambda: Builtins.make_app_insights_handler(manager, available=True),
        replace=True,
    )
    root = logging.getLogger()
    try:
        assert Transports.enable_transport("app_insights") is True
        assert manager.added in root.handlers
        # disable detaches the handler from root (suppress semantics).
        assert Transports.disable_transport("app_insights") is True
        assert manager.added not in root.handlers
    finally:
        Transports.register_transport(
            "app_insights", Builtins.make_app_insights_handler, replace=True
        )


def test_make_handler_delegates_to_configure() -> None:
    manager = AttachingTelemetryManager()

    handler = Builtins.make_app_insights_handler(manager, available=True)
    # The factory pulls the handler back off root so the registry owns it.
    assert manager.configurations == [None]
    assert handler is manager.added
    assert manager.added not in logging.getLogger().handlers


def test_availability_defaults_to_what_the_telemetry_manager_found() -> None:
    manager = InMemoryTelemetryManager()
    assert Builtins.make_app_insights_handler(manager) is None
    assert manager.configurations == ([None] if TelemetryManager.TELEMETRY_AVAILABLE else [])
