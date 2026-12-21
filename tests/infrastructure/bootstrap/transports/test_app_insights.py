# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""App Insights transport: delegation, unavailable no-op, detach-on-disable."""

from __future__ import annotations

import logging

from vibey.infrastructure.bootstrap.services.builtins import Builtins
from vibey.infrastructure.bootstrap.services.transports import Transports


def test_unavailable_telemetry_is_soft_noop(monkeypatch) -> None:
    monkeypatch.setattr(
        "vibey.infrastructure.bootstrap.services.telemetry_manager.TelemetryManager.TELEMETRY_AVAILABLE",
        False,
        raising=False,
    )
    assert Transports.enable_transport("app_insights") is False
    assert Transports.list_transports()["app_insights"]["enabled"] is False


def test_delegates_to_telemetry_and_registry_owns_handler(monkeypatch) -> None:
    sentinel = logging.NullHandler()

    def fake_factory() -> logging.Handler:
        return sentinel

    # Replace the factory so we don't need a real Azure Monitor exporter.
    monkeypatch.setattr(Builtins, "make_app_insights_handler", fake_factory)
    from vibey.infrastructure.bootstrap.services.transports import Transports

    Transports.register_transport("app_insights", fake_factory, replace=True)

    root = logging.getLogger()
    assert Transports.enable_transport("app_insights") is True
    assert sentinel in root.handlers
    # disable detaches the handler from root (suppress semantics).
    assert Transports.disable_transport("app_insights") is True
    assert sentinel not in root.handlers


def test_make_handler_delegates_to_configure(monkeypatch) -> None:
    from vibey.infrastructure.bootstrap.services.telemetry_manager import TelemetryManager

    monkeypatch.setattr(TelemetryManager, "TELEMETRY_AVAILABLE", True, raising=False)
    called: dict[str, object] = {}
    added = logging.NullHandler()

    def fake_configure(*a, **k):  # noqa: ANN002, ANN003
        called["configured"] = True
        logging.getLogger().addHandler(added)
        return True

    monkeypatch.setattr(TelemetryManager.telemetry_manager_instance(), "configure", fake_configure)

    handler = Builtins.make_app_insights_handler()
    # The factory pulls the handler back off root so the registry owns it.
    assert called.get("configured") is True
    assert handler is added
    assert added not in logging.getLogger().handlers
