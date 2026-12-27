# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ScriptedVisualProvider` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.domain.engine.services.interfaces.visual_inventory_interface import (
        VisualInventoryInterface,
    )


@runtime_checkable
class ScriptedVisualProviderInterface(Protocol):
    async def inventory(self, events: Sequence[DesignEvent]) -> VisualInventoryInterface: ...
