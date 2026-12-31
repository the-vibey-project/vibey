# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignSkipService` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.design_skip_report import DesignSkipReport
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.direct_build import DirectBuild
    from vibey.domain.engine.services.interfaces.design_spec_interface import DesignSpecInterface


@runtime_checkable
class DesignSkipServiceInterface(Protocol):
    async def task(self, project_id: UUID) -> str:
        """The intake and every question already answered; empty when there is no intake."""
        ...

    async def project(self, project_id: UUID) -> ProjectRecord:
        """The project, if it can skip DESIGN now."""
        ...

    async def preview(self, project_id: UUID) -> DesignSkipReport: ...

    async def skip(
        self,
        project: ProjectRecord,
        *,
        spec: DesignSpecInterface,
        direct: DirectBuild,
        by: str,
    ) -> ProjectRecord:
        """Save the spec that says what was asked and start BUILD."""
        ...
