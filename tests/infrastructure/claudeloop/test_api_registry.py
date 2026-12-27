# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/api/registry.py — command path registry."""

from __future__ import annotations

from vibey.infrastructure.claudeloop.controllers.registry import Registry


def test_register_and_clear() -> None:
    Registry.clear_registry()
    assert len(Registry.REGISTERED_COMMAND_PATHS) == 0
    Registry.register_command_path("messages.create")
    Registry.register_command_path("models.list")
    assert "messages.create" in Registry.REGISTERED_COMMAND_PATHS
    assert len(Registry.REGISTERED_COMMAND_PATHS) == 2
    Registry.clear_registry()
    assert len(Registry.REGISTERED_COMMAND_PATHS) == 0


def test_register_idempotent() -> None:
    Registry.clear_registry()
    Registry.register_command_path("messages.create")
    Registry.register_command_path("messages.create")
    assert len(Registry.REGISTERED_COMMAND_PATHS) == 1
    Registry.clear_registry()
