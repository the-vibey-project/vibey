# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A pinned command run through a loop. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.async_subprocess_executor_interface import (
    AsyncSubprocessExecutorInterface,
)


@runtime_checkable
class LoopCommandExecutorInterface(AsyncSubprocessExecutorInterface, Protocol):
    """The service-mode twin of the local executor: the same port, never a second one."""
