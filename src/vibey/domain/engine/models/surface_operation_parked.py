# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SurfaceOperationParked(VibeyError, RuntimeError):
    """A surface operation whose outcome is unknown, or that failed where nobody was waiting,
    parked for a person (ADR-0047 section 6). A `RuntimeError`, like `SurfaceLaneUnavailable`."""

    def __init__(self, surface: str, operation: str, op_id: str) -> None:
        self.surface = surface
        self.operation = operation
        self.op_id = op_id
        super().__init__(
            f"{surface}.{operation} (op {op_id}) is parked: its outcome is unknown, or it "
            f"failed where nobody was waiting. See `vibey surface dead-letters --surface "
            f"{surface}`; a person decides with `vibey surface requeue <id>`."
        )
