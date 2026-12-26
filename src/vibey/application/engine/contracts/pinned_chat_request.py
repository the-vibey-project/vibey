# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PinnedChatRequest:
    """One schema-constrained question for the sovereign loop, on a pinned model (#520).

    `model_pin` is the model asked for, or None for the loop's own. `caller` names the
    component asking, so the routed run can be attributed."""

    system: str
    user: str
    schema: Mapping[str, object]
    model_pin: str | None
    num_ctx: int
    caller: str

    def __post_init__(self) -> None:
        if self.num_ctx < 1:
            raise ValueError("num_ctx must be at least 1")
        if not self.caller.strip():
            raise ValueError("caller must name the asking component")
        if self.model_pin is not None and not self.model_pin.strip():
            raise ValueError("model_pin must be None or a model name")
