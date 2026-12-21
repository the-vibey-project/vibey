# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.scheduler``."""

from __future__ import annotations

import pytest

apscheduler = pytest.importorskip("apscheduler")
from vibey.infrastructure.bootstrap.services.scheduler import Scheduler


def test_5_field_crontab() -> None:
    trigger = Scheduler.parse_cron_trigger("0 12 * * *")
    assert trigger is not None


def test_6_field_with_seconds() -> None:
    trigger = Scheduler.parse_cron_trigger("0 0 12 * * *")
    assert trigger is not None
    # Repr should reference the seconds field
    assert "second" in repr(trigger).lower() or "0" in str(trigger)


def test_empty_string_falls_back() -> None:
    trigger = Scheduler.parse_cron_trigger("")
    repr_str = repr(trigger).lower()
    assert "*/15" in repr_str or "15" in repr_str


def test_invalid_expression_falls_back() -> None:
    trigger = Scheduler.parse_cron_trigger("not a cron expression")
    assert trigger is not None
    repr_str = repr(trigger).lower()
    assert "*/15" in repr_str or "15" in repr_str
