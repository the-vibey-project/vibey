# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_failure_history_interface import (
    JobFailureHistoryInterface,
)


@runtime_checkable
class PostgresJobFailureHistoryInterface(JobFailureHistoryInterface, Protocol):
    """Records a job's failures on the ledger and reads the latest back, newest first."""
