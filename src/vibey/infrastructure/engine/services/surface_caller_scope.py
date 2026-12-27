# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)


class SurfaceCallerScope(SurfaceCallerScopeInterface):
    """A context variable, so nested bindings restore and each asyncio task sees its own.

    The surface ports carry no project (sub-doctrine 7.c wants one on the ledger), and adding
    it to every port would leak orchestration into all of them.
    """

    def __init__(self, *, process: str) -> None:
        if not process:
            raise ValueError("process must not be empty")
        self._process = process
        self._bound: ContextVar[SurfaceCaller | None] = ContextVar("surface_caller", default=None)

    @property
    def process(self) -> str:
        return self._process

    def current(self) -> SurfaceCaller:
        return self._bound.get() or SurfaceCaller(process=self._process)

    @contextmanager
    def bind(self, *, project_id: UUID, job_id: UUID | None = None) -> Iterator[SurfaceCaller]:
        caller = SurfaceCaller(self._process, project_id, job_id)
        token = self._bound.set(caller)
        try:
            yield caller
        finally:
            self._bound.reset(token)

    @staticmethod
    def default_process() -> str:
        return f"{socket.gethostname()}:{os.getpid()}"
