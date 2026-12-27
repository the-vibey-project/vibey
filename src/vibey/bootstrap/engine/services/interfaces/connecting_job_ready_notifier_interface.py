# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The composition-root resource contract.

``bootstrap.py`` owns concrete wiring, so lower layers must not import its
resource bundle.  This protocol is only for callers that need to pass the
assembled graph around without taking a dependency on the composition root.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)


@runtime_checkable
class ConnectingJobReadyNotifierInterface(JobReadyNotifierInterface, Protocol):
    """A job-ready notifier that holds a connection the composition root opens and closes."""

    async def connect(self) -> None: ...

    async def close(self) -> None: ...
