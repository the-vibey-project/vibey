# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)


@dataclass(frozen=True, slots=True)
class SessionRef:
    """A resolved reference to a Claude Code session."""

    session_id: str
    cwd: str
    last_modified: datetime | None = None
    git_branch: str | None = None
    first_prompt_preview: str | None = None

    def __post_init__(self) -> None:
        if not self.session_id.strip():
            raise InvalidSessionSelectorError("session_id must not be blank")
        if not self.cwd.strip():
            raise InvalidSessionSelectorError("cwd must not be blank")
