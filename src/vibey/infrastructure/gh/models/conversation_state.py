# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConversationState:
    """How much has already been said on one thread, stored on the thread itself."""

    subject: int
    interactions: int = 0
    last_comment_id: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)
