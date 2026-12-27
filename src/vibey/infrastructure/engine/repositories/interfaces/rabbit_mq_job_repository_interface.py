# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `RabbitMqJobRepository`: the job queue delivered by a broker."""

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)


@runtime_checkable
class RabbitMqJobRepositoryInterface(JobRepositoryInterface, Protocol):
    async def stop(self) -> int: ...
