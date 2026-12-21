# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VisualAssetEvidence` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.services.interfaces.visual_inventory_interface import (
        VisualInventoryInterface,
    )


@runtime_checkable
class VisualAssetEvidenceInterface(Protocol):
    async def unresolved(
        self, project: ProjectRecord, inventory: VisualInventoryInterface
    ) -> tuple[str, ...]: ...
