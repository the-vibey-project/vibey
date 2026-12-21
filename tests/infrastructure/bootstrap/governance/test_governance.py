# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Governance module tests."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services.budget_guard import BudgetGuard
from vibey.infrastructure.bootstrap.services.governance import Governance
from vibey.infrastructure.bootstrap.services.usage_tracker import UsageTracker


def test_budget_guard_denies_over_budget() -> None:
    guard = BudgetGuard()
    guard.set_budget("proj", "2026-06", 10.0)
    guard.commit("proj", "2026-06", 9.0)
    check = guard.check("proj", "2026-06", 2.0)
    assert check.allowed is False


def test_track_usage_records() -> None:
    tracker = UsageTracker()
    Governance.track_usage("openai", 100, "tokens", tracker=tracker)
    snap = tracker.snapshot()
    assert snap[0]["service"] == "openai"


def test_track_usage_without_a_tracker_uses_the_shared_default() -> None:
    Governance._default_tracker_instance.cache_clear()
    Governance.track_usage("svc-default", 1, "calls")
    snap = Governance._default_tracker_instance().snapshot()
    assert snap[0]["service"] == "svc-default"
    Governance._default_tracker_instance.cache_clear()
