# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class MalformedSurfaceMessage(VibeyError):
    """A surface-lane wire message that is not one (ADR-0047 section 5). Keeps the reason."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"malformed surface message: {reason}")
