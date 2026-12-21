# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.services.interfaces.cycle_caps_interface import CycleCapsInterface

type CapValue = float | int | None


@dataclass(frozen=True, slots=True)
class CycleCaps(CycleCapsInterface):
    """The caps in force for each of a project's cycles. `None` is uncapped."""

    max_dollars: float | None = None
    max_turns: int | None = None

    def value_of(self, cap: CapField) -> CapValue:
        return self.max_dollars if cap is CapField.MAX_CYCLE_DOLLARS else self.max_turns
