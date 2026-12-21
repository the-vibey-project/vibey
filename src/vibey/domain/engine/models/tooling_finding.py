# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.engine.services.llm_tooling import LlmTooling


@dataclass(frozen=True, slots=True)
class ToolingFinding:
    """One client's one surface."""

    client_id: str
    surface: LlmTooling.ToolingSurface
    state: LlmTooling.SurfaceState
    detail: str

    @property
    def mark(self) -> str:
        """As `vibey doctor` marks it: present `PASS`, missing `WARN`, not applicable
        `UNKNOWN`. A missing surface never fails doctor."""
        from vibey.domain.engine.services.llm_tooling import LlmTooling

        return LlmTooling.MARKS[self.state]

    @property
    def name(self) -> str:
        return f"{self.client_id}:{self.surface}"
