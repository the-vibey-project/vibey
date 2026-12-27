# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class HandoffInputsMissing(VibeyError):
    """A handed-off BUILD run cannot be given the inputs its predecessor was given: a digest the
    wind-down pinned has no row or no object in the store, or the run would be given others
    (SP-LOOPS Phase 3c). Never a silent partial: the job parks for a person."""
