# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class UnknownLane(VibeyError, LookupError):
    """No listed lane has the given events file. The hub reads only files it found as
    lanes, so a path that is not one is refused rather than opened (ADR-0067)."""
