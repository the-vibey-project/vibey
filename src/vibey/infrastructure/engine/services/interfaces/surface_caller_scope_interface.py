# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Who a surface operation is made for, bound by the caller around the calls it makes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from uuid import UUID

    from vibey.domain.engine.models.surface_caller import SurfaceCaller


@runtime_checkable
class SurfaceCallerScopeInterface(Protocol):
    @property
    def process(self) -> str: ...

    def current(self) -> SurfaceCaller:
        """The bound caller, or one that names only this process."""
        ...

    def bind(
        self, *, project_id: UUID, job_id: UUID | None = None
    ) -> AbstractContextManager[SurfaceCaller]:
        """The caller for the body; the previous one comes back when it ends."""
        ...
