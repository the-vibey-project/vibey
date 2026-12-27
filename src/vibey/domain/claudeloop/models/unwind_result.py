# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.save_point_ref import SavePointRef


@dataclass(frozen=True, slots=True)
class UnwindResult:
    to: SavePointRef
    backup_ref: str | None
    restored_sha: str
