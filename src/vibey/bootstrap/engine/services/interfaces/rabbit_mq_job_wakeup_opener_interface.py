# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `RabbitMqJobWakeupOpener`: the job wakeup opener over an already composed broker."""

from typing import Protocol, runtime_checkable

from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)


@runtime_checkable
class RabbitMqJobWakeupOpenerInterface(JobWakeupOpenerInterface, Protocol):
    """Adds nothing to the port: the CLI sees only `open` and `close`."""
