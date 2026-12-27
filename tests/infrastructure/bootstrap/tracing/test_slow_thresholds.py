# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.slow_thresholds``."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.services.slow_thresholds import SlowThresholds


@pytest.fixture(autouse=True)
def _reset() -> None:
    SlowThresholds.reset_slow_thresholds()


def test_default_returns_known_op() -> None:
    assert SlowThresholds.default_slow_threshold("pipeline.process") == 180.0


def test_default_returns_none_for_unknown() -> None:
    assert SlowThresholds.default_slow_threshold("nonexistent.op") is None


def test_register_overrides_default() -> None:
    SlowThresholds.register_slow_threshold("pipeline.process", 30.0)
    assert SlowThresholds.default_slow_threshold("pipeline.process") == 30.0


def test_register_extends_with_new_op() -> None:
    SlowThresholds.register_slow_threshold("custom.op", 5.5)
    assert SlowThresholds.default_slow_threshold("custom.op") == 5.5


def test_reset_refuses_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError):
        SlowThresholds.reset_slow_thresholds()
