# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A command executor that contains what it spawns (#283)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)


@runtime_checkable
class ContainedCommandExecutorInterface(CommandExecutorInterface, Protocol):
    """Runs a command in its own process group, and kills that group on the way out."""
