# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Run one command and wait for it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.infrastructure.engine.models.command_result import CommandResult


@runtime_checkable
class SyncCommandRunnerInterface(Protocol):
    def run(
        self, argv: tuple[str, ...], *, timeout: float, env: Mapping[str, str] | None = None
    ) -> CommandResult:
        """`OSError` when it cannot start, `subprocess.TimeoutExpired` past `timeout`.

        `env` replaces the caller's environment when given."""
        ...
