# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)


@runtime_checkable
class PostgresJobRepositoryInterface(JobRepositoryInterface, Protocol):
    """The Postgres implementation of the durable job repository port."""
