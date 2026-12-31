# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a project leaves DESIGN without finishing it; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.design_skip_report import DesignSkipReport
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.direct_build import DirectBuild


@runtime_checkable
class DesignSkipStoreInterface(Protocol):
    async def preview(self, project_id: UUID) -> DesignSkipReport:
        """What a skip would stop. Changes nothing."""
        ...

    async def skip(
        self, project_id: UUID, *, direct: DirectBuild, criteria: int, by: str
    ) -> ProjectRecord:
        """In one transaction: cancel unfinished DESIGN jobs, withdraw open questions, move to
        BUILD and queue its plan. Raises `DesignSkipRefused` when the project is not in DESIGN
        or a DESIGN job is running, and changes nothing."""
        ...
