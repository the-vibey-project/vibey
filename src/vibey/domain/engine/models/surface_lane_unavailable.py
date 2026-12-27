# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SurfaceLaneUnavailable(VibeyError, RuntimeError):
    """A surface lane did not answer (ADR-0047 section 6). A `RuntimeError`, so code that
    handles today's adapter errors handles it too; the message names the command to run."""

    def __init__(self, surface: str, reason: str) -> None:
        self.surface = surface
        self.reason = reason
        super().__init__(
            f"the {surface} surface lane is unavailable: {reason}. "
            f"Start it with `vibey surface serve {surface}`, and check the bus "
            "(VIBEY_BUS_AMQP_URL)."
        )
