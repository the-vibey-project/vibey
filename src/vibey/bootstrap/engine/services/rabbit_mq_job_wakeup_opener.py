# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hands the CLI the broker wakeup: nothing to connect, nothing to release."""

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.bootstrap.engine.services.interfaces.rabbit_mq_job_wakeup_opener_interface import (
    RabbitMqJobWakeupOpenerInterface,
)


class RabbitMqJobWakeupOpener(RabbitMqJobWakeupOpenerInterface):
    def __init__(self, wakeup: JobReadyNotifierInterface) -> None:
        self._wakeup = wakeup

    async def open(self) -> JobReadyNotifierInterface:
        return self._wakeup

    async def close(self, notifier: JobReadyNotifierInterface) -> None:
        del notifier
