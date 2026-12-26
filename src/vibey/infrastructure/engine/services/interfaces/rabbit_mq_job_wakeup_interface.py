# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RabbitMqJobWakeup` offers: the job-ready notifier port, over the broker."""

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)


@runtime_checkable
class RabbitMqJobWakeupInterface(JobReadyNotifierInterface, Protocol):
    pass
