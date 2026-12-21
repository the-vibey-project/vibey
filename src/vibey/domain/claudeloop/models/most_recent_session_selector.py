# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)


@dataclass(frozen=True, slots=True)
class MostRecentSessionSelector:
    """Auto-select the most recently modified session for a working directory."""

    cwd: str

    def __post_init__(self) -> None:
        if not self.cwd.strip():
            raise InvalidSessionSelectorError("cwd must not be blank")
