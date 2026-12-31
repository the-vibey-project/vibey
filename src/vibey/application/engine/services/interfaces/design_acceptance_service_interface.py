# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignAcceptanceService` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.direct_build import DirectBuild
    from vibey.domain.engine.models.visual_decision import VisualDecision


@runtime_checkable
class DesignAcceptanceServiceInterface(Protocol):
    async def accept(
        self,
        project_id: UUID,
        *,
        visual_choice: VisualDecision = ...,
        accepted_by: str | None = ...,
        direct: DirectBuild | None = ...,
    ) -> ProjectRecord: ...
