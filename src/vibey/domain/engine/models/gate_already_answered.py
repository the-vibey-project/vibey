# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class GateAlreadyAnswered(VibeyError):
    """A gate was answered once already, by another request, so this answer was not
    recorded (compare-and-set on `answered_at IS NULL`). The first answer stands; a
    gate is never answered twice. Replaying the SAME request is not this error: it is
    a no-op that reports the answer already recorded."""

    def __init__(
        self,
        gate_id: object,
        *,
        answered_by: str | None,
        answered_at: object,
        same_request: bool = False,
    ) -> None:
        self.gate_id = gate_id
        self.answered_by = answered_by
        self.answered_at = answered_at
        self.same_request = same_request
        why = (
            "this request id was already used for a different answer"
            if same_request
            else "a different request answered it first"
        )
        super().__init__(
            f"gate {gate_id} was already answered by {answered_by} at {answered_at}; "
            f"{why}, so this answer was not recorded"
        )
