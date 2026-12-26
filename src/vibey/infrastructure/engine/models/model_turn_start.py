# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ModelTurnStart:
    """What was about to be asked of a model. One `ask` is one turn; `prompt_chars` and
    `num_ctx` describe its first request (a retry may open a larger window)."""

    turn_id: UUID
    model: str
    endpoint: str
    prompt_chars: int
    num_ctx: int
    answer_keys: tuple[str, ...]
    started_at: datetime
