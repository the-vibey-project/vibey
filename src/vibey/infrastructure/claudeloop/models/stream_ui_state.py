# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StreamUiState:
    run_id: str = ""
    trace_id: str = ""
    model: str = ""
    effort: str = ""
    attempt: int = 0
    phase: str = ""
    spend: float = 0.0
    assistant: str = ""
    tools: list[str] = field(default_factory=list)
