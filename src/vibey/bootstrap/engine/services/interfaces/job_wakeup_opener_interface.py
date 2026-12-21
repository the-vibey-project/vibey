# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
        JobReadyNotifierInterface,
    )


@runtime_checkable
class JobWakeupOpenerInterface(Protocol):
    """Opens and closes the job-ready wakeup, so the CLI never names a queue backend."""

    async def open(self) -> JobReadyNotifierInterface:
        """A connected notifier for this process to wait on."""
        ...

    async def close(self, notifier: JobReadyNotifierInterface) -> None:
        """Release what `open` returned; a notifier with nothing to release is left as it is."""
        ...
