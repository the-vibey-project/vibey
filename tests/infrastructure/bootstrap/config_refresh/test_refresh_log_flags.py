# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.config_refresh.ConfigRefresh.refresh_log_flags``."""

from __future__ import annotations

import logging

import pytest

from vibey.infrastructure.bootstrap.services.config_refresh import ConfigRefresh
from vibey.infrastructure.bootstrap.services.counters import Counters


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch) -> None:
    Counters._reset_counters()
    for k in ("LOG_LEVEL", "DEBUG_LOGGING_ENABLED", "USE_MOCK_BOOTSTRAP"):
        monkeypatch.delenv(k, raising=False)


def test_mock_short_circuits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "true")
    # No counter bumps — pure no-op.
    ConfigRefresh.refresh_log_flags()
    assert Counters.counter_snapshot() == {}


def test_missing_refresh_setting_is_ok() -> None:
    assert ConfigRefresh.refresh_log_flags(facade=object()) is None


def test_level_change_triggers_reconfigure(monkeypatch: pytest.MonkeyPatch) -> None:
    # Start at INFO
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    from vibey.infrastructure.bootstrap.services._strict_logger import _StrictLogger

    _StrictLogger.configure_logging()
    assert logging.getLogger().getEffectiveLevel() == logging.INFO
    # Flip to WARNING and trigger refresh
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    ConfigRefresh.refresh_log_flags()
    assert logging.getLogger().getEffectiveLevel() == logging.WARNING
    assert Counters.counter_snapshot().get("log_flag_refresh.level_changed", 0) >= 1


def test_remote_read_exception_bumps_counter() -> None:
    class RaisingFacade:
        def refresh_setting(self, *names: str) -> None:
            raise RuntimeError("network down")

    ConfigRefresh.refresh_log_flags(facade=RaisingFacade())
    assert Counters.counter_snapshot().get("log_flag_refresh.remote_read_failed", 0) >= 1
