# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.dispatcher``."""

from __future__ import annotations

import sys
import time
from typing import Any

import pytest

from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher


@pytest.fixture
def calls() -> list[tuple[list[str], str, str]]:
    received: list[tuple[list[str], str, str]] = []

    def sender(recipients: list[str], subject: str, body: str) -> None:
        received.append((recipients, subject, body))

    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])
    yield received
    Dispatcher.reset_state()


def test_dedup_within_window(calls: list[tuple[list[str], str, str]]) -> None:
    for _ in range(3):
        Dispatcher.alert_dev_team(AlertSeverity.CRITICAL, "db down", dedup_key="dbd")
    assert len(calls) == 1


def test_dedup_releases_after_window(
    calls: list[tuple[list[str], str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALERT_DEDUP_WINDOW_SECONDS", "0.1")
    Dispatcher.alert_dev_team(AlertSeverity.CRITICAL, "subj1", dedup_key="k1")
    time.sleep(0.2)
    Dispatcher.alert_dev_team(AlertSeverity.CRITICAL, "subj1", dedup_key="k1")
    assert len(calls) == 2


def test_rate_limit_folds_into_digest(
    calls: list[tuple[list[str], str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALERT_MAX_PER_HOUR", "2")
    for i in range(5):
        Dispatcher.alert_dev_team(
            AlertSeverity.CRITICAL, f"distinct subject {i}", dedup_key=f"k{i}"
        )
    assert len(calls) == 2
    pending = Dispatcher.drain_pending_alerts()
    assert len(pending) == 3


def test_escalation_promotes_after_threshold(
    calls: list[tuple[list[str], str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALERT_ESCALATE_AFTER", "3")
    monkeypatch.setenv("ALERT_ESCALATE_WINDOW_SECONDS", "30")
    monkeypatch.setenv("ALERT_DEDUP_WINDOW_SECONDS", "0.001")
    # Fire three distinct dedup keys to bypass dedup, but with same escalation key
    for i in range(3):
        time.sleep(0.005)
        Dispatcher.alert_dev_team(
            AlertSeverity.ERROR,
            f"db slow #{i}",
            dedup_key="db_slow",
        )
    # Expect one CRITICAL email from escalation
    escalated = [c for c in calls if "[ESCALATED]" in c[1]]
    assert escalated, f"expected an [ESCALATED] email, got {calls}"


def test_kill_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[Any] = []

    def sender(*args: Any) -> None:
        received.append(args)

    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])
    monkeypatch.setenv("DEV_ALERTS_ENABLED", "false")
    Dispatcher.alert_dev_team(AlertSeverity.CRITICAL, "subj", dedup_key="k")
    assert received == []
    # Kill switch should NOT add to pending digest either.
    assert Dispatcher.drain_pending_alerts() == []
    Dispatcher.reset_state()


def test_swallows_dispatcher_exception() -> None:
    Dispatcher.reset_state()

    def bad_sender(*args: Any) -> None:
        raise RuntimeError("network down")

    Dispatcher.register_dispatcher(bad_sender, recipients=["ops@example.com"])
    # Should not raise.
    Dispatcher.alert_dev_team(AlertSeverity.CRITICAL, "subj", dedup_key="k")
    pending = Dispatcher.drain_pending_alerts()
    assert any(p.dedup_key == "k" for p in pending)
    Dispatcher.reset_state()


def test_global_exception_hook_fires_critical() -> None:
    Dispatcher.reset_state()
    received: list[tuple[list[str], str, str]] = []

    def sender(recipients: list[str], subject: str, body: str) -> None:
        received.append((recipients, subject, body))

    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])
    Dispatcher.install_global_exception_hooks()
    try:
        sys.excepthook(ValueError, ValueError("hook test"), None)  # type: ignore[misc]
    except Exception:  # noqa: BLE001
        pass
    matched = [r for r in received if "ValueError" in r[1]]
    assert matched
    Dispatcher.reset_state()
