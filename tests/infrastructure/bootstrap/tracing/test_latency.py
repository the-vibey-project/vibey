# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services._latency_samples``."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples


@pytest.fixture(autouse=True)
def _reset() -> None:
    _LatencySamples.reset_latency_state()


def test_downsample_at_cap() -> None:
    for i in range(2000):
        _LatencySamples._record_latency("downsample_op", float(i) / 100, error=False, slow=False)
    assert len(_LatencySamples._HIST["downsample_op"].samples) <= _LatencySamples._HIST_CAP


def test_percentiles_monotonic() -> None:
    for i in range(1, 1001):
        _LatencySamples._record_latency(
            "percentiles_op", float(i) / 1000.0, error=False, slow=False
        )
    snap = _LatencySamples.latency_snapshot()["percentiles_op"]
    assert snap["p50"] <= snap["p95"] <= snap["p99"] <= snap["max"]


def test_error_counter_increments() -> None:
    _LatencySamples._record_latency("err_op", 0.1, error=True, slow=False)
    _LatencySamples._record_latency("err_op", 0.2, error=True, slow=False)
    _LatencySamples._record_latency("err_op", 0.3, error=False, slow=False)
    snap = _LatencySamples.latency_snapshot()["err_op"]
    assert snap["count"] == 3
    assert snap["errors"] == 2


def test_reset_refuses_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError):
        _LatencySamples.reset_latency_state()
