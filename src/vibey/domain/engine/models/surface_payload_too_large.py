# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SurfacePayloadTooLarge(VibeyError, ValueError):
    """A surface payload that encodes to more bytes than the bus carries inline (ADR-0047
    section 5). Names the key and the variable that raise the limit."""

    def __init__(self, surface: str, operation: str, size: int, limit: int) -> None:
        self.surface = surface
        self.operation = operation
        self.size = size
        self.limit = limit
        super().__init__(
            f"{surface}.{operation} encodes to {size} bytes, over the {limit}-byte limit "
            "([surfaces] inline_max_bytes, VIBEY_SURFACES_INLINE_MAX_BYTES)"
        )
