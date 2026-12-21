# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Lifecycle` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.lifecycle_refused import LifecycleRefused
    from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult


@runtime_checkable
class LifecycleInterface(Protocol):
    @staticmethod
    def refusal(command: str, result: HubCommandResult) -> LifecycleRefused:
        """The refusal a failed `vibey` command is, read from its exit code, in its own words."""
        ...
