# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class JobReadyNotifierInterface(Protocol):
    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        """Blocks until a job-ready notification arrives or timeout elapses.
        Returns True if notified, False on timeout (the poll fallback).

        `project_id` None waits for any project's notification: the wake-up of a worker
        that serves every project (#1189)."""
        ...
