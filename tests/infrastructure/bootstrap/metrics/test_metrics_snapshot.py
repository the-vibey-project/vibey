# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.metrics.Metrics.build_metrics_snapshot``."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services.metrics import Metrics


def test_always_includes_latency_and_counters() -> None:
    snap = Metrics.build_metrics_snapshot()
    assert "latency" in snap
    assert "alert_counters" in snap


def test_includes_bootstrap_initialized() -> None:
    snap = Metrics.build_metrics_snapshot()
    assert "bootstrap_initialized" in snap


def test_includes_optional_sections_when_modules_installed() -> None:
    snap = Metrics.build_metrics_snapshot()
    # openai + heartbeat are part of this repo, so always present.
    assert "ai_usage" in snap
    assert "last_sb_settle_age_seconds" in snap
