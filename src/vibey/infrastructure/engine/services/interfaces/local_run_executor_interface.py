# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A loop's run executor. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.local_run_interface import LocalRunInterface

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.contracts.run_request import RunRequest


@runtime_checkable
class LocalRunExecutorInterface(Protocol):
    """Runs one request as its own adapter's subprocess, and nothing else."""

    def reason_to_reject(self, request: RunRequest) -> str | None:
        """Why this loop will not run `request`, or None when it will."""
        ...

    async def start(
        self, request: RunRequest, *, env_overlay: Mapping[str, str]
    ) -> LocalRunInterface:
        """Start `request`; call only after `reason_to_reject` returned None."""
        ...
