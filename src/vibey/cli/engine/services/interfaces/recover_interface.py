# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Recover` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
        WorkerStopperInterface,
    )


@runtime_checkable
class RecoverInterface(Protocol):
    @staticmethod
    def stop_workers(
        stopper: WorkerStopperInterface,
        *,
        grace_seconds: float,
        dry_run: bool,
        project_id: str | None = ...,
        include_shared: bool = ...,
        shared_blocks: bool = ...,
    ) -> bool:
        """Show the `vibey worker` processes this user is running, and stop them unless `dry_run`."""
        ...
