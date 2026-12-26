# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AwsCredentialedExecutor` offers: a command executor. Interfaces declare."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)


@runtime_checkable
class AwsCredentialedExecutorInterface(CommandExecutorInterface, Protocol):
    """Runs a command whose only AWS variables are the declared credentials."""
