# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.screen_surface import ScreenSurface
from vibey.domain.engine.services.interfaces.visual_inventory_interface import (
    VisualInventoryInterface,
)


@dataclass(frozen=True, slots=True)
class VisualInventory(VisualInventoryInterface):
    surfaces: tuple[ScreenSurface, ...]

    def is_complete(self) -> tuple[str, ...]:
        """Returns violations; empty means the inventory can enter visual.plan.

        Task 5.7's done condition, verbatim: every create/update surface,
        responsive state, accessibility requirement, and media manifest entry
        must be represented.
        """
        violations = []
        if not self.surfaces:
            violations.append("at least one screen surface is required")
        for surface in self.surfaces:
            if not surface.responsive_states:
                violations.append(f"screen {surface.screen_id!r} has no responsive states")
            if not surface.accessibility_requirements:
                violations.append(f"screen {surface.screen_id!r} has no accessibility requirements")
            if not surface.media_manifest:
                violations.append(f"screen {surface.screen_id!r} has no media manifest entries")
        return tuple(violations)
