# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam behind `--auto-accept-design`: `application/design_auto_accept.py` (ADR-0016).

Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.direct_build import DirectBuild
    from vibey.domain.engine.models.visual_decision import VisualDecision


@runtime_checkable
class DesignAcceptorInterface(Protocol):
    """What accepts a finished DESIGN spec: `DesignAcceptanceService`."""

    async def accept(
        self,
        project_id: UUID,
        *,
        visual_choice: VisualDecision = ...,
        accepted_by: str | None = ...,
        direct: DirectBuild | None = ...,
    ) -> ProjectRecord:
        """Accept the project's spec; `accepted_by` is written on the ledger event."""
        ...
