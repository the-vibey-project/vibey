# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Registry behavior: register/enable/disable/list + reconcile + idempotency."""

from __future__ import annotations

import logging

import pytest

from vibey.infrastructure.bootstrap.services.transports import Transports


def _counting_factory(box: dict[str, int]):
    def factory() -> logging.Handler:
        box["built"] = box.get("built", 0) + 1
        return logging.NullHandler()

    return factory


def test_register_rejects_duplicate_without_replace() -> None:
    Transports.register_transport("custom", lambda: logging.NullHandler())
    with pytest.raises(ValueError):
        Transports.register_transport("custom", lambda: logging.NullHandler())


def test_register_replace_allowed() -> None:
    Transports.register_transport("custom", lambda: logging.NullHandler())
    Transports.register_transport("custom", lambda: logging.NullHandler(), replace=True)
    assert "custom" in Transports.list_transports()


def test_register_empty_name_rejected() -> None:
    with pytest.raises(ValueError):
        Transports.register_transport("", lambda: logging.NullHandler())


def test_enable_adds_exactly_one_handler_idempotent() -> None:
    box: dict[str, int] = {}
    Transports.register_transport("custom", _counting_factory(box))
    root = logging.getLogger()
    before = len(root.handlers)

    assert Transports.enable_transport("custom") is True
    assert Transports.enable_transport("custom") is False  # idempotent
    assert len(root.handlers) == before + 1
    assert box["built"] == 1


def test_disable_removes_and_closes() -> None:
    closed: dict[str, bool] = {}

    class _H(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:  # pragma: no cover
            pass

        def close(self) -> None:
            closed["yes"] = True
            super().close()

    Transports.register_transport("custom", lambda: _H())
    root = logging.getLogger()
    before = len(root.handlers)
    Transports.enable_transport("custom")
    assert Transports.disable_transport("custom") is True
    assert Transports.disable_transport("custom") is False  # idempotent
    assert len(root.handlers) == before
    assert closed.get("yes") is True


def test_factory_returning_none_is_soft_noop() -> None:
    Transports.register_transport("custom", lambda: None)
    assert Transports.enable_transport("custom") is False
    assert Transports.list_transports()["custom"]["enabled"] is False


def test_enable_unregistered_raises() -> None:
    with pytest.raises(ValueError):
        Transports.enable_transport("nope")


def test_list_transports_reports_state() -> None:
    snap = Transports.list_transports()
    assert snap["console"] == {"registered": True, "enabled": False}
    Transports.enable_transport("console")
    assert Transports.list_transports()["console"]["enabled"] is True


def test_reconcile_after_external_handler_removal() -> None:
    Transports.register_transport("custom", lambda: logging.NullHandler())
    Transports.enable_transport("custom")
    handler = Transports._active["custom"]
    # Simulate configure_logging()'s basicConfig(force=True) wiping handlers.
    logging.getLogger().removeHandler(handler)
    # list_transports reconciles -> custom no longer enabled.
    assert Transports.list_transports()["custom"]["enabled"] is False
    # Re-enabling re-adds cleanly (no stale _active entry blocking it).
    assert Transports.enable_transport("custom") is True
