# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import contextlib
from collections.abc import Iterator
from contextvars import ContextVar
from typing import ClassVar

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.job_scope_interface import JobScopeInterface


class JobScope(JobScopeInterface):
    """The job this context is running, so a port beneath the handler can name it (7.c)
    without a job parameter through every call. A ContextVar: it survives `await`, reaches
    tasks created inside, and never leaks between concurrent jobs."""

    _production: ClassVar[JobScopeInterface | None] = None

    @classmethod
    def production(cls) -> JobScopeInterface:
        """The one production scope: the worker and whatever records against its job
        must share it."""
        if cls._production is None:
            cls._production = cls()
        return cls._production

    def __init__(self) -> None:
        # One variable per instance, so two scopes never see each other's jobs.
        self._job: ContextVar[JobRecord | None] = ContextVar("vibey_running_job", default=None)

    def current(self) -> JobRecord | None:
        return self._job.get()

    @contextlib.contextmanager
    def bound(self, job: JobRecord) -> Iterator[JobRecord]:
        token = self._job.set(job)
        try:
            yield job
        finally:
            self._job.reset(token)
