# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.services.permission import Permission


@dataclass(frozen=True, slots=True)
class SetPermissionModeCommand:
    """Change Agent SDK permission mode at the next turn boundary."""

    mode: str

    def __post_init__(self) -> None:
        Permission.parse_user_permission_mode(self.mode)
