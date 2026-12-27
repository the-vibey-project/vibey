# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.vibey_error import VibeyError

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.slot_hold import SlotHold


class SlotHeld(VibeyError):
    """Selection planned a hold: the job waits in the queue for a local slot."""

    def __init__(self, hold: SlotHold) -> None:
        super().__init__(hold.detail)
        self.hold = hold
