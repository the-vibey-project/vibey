# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Service Bus async extension tests."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services.async_ext import AsyncExt
from vibey.infrastructure.bootstrap.services.replay_guard import ReplayGuard


def test_replay_guard_dedupes() -> None:
    guard = ReplayGuard(max_size=100, ttl_seconds=60.0)
    assert guard.seen("msg-1") is False
    assert guard.seen("msg-1") is True


def test_service_bus_transport_type_default() -> None:
    assert AsyncExt.service_bus_transport_type() in ("amqp", "websocket")
