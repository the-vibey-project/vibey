# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChatUpdate:
    """Pure description of how one event should mutate the chat panes."""

    clear: bool = False
    assistant_lines: list[str] = field(default_factory=list)
    tool_lines: list[str] = field(default_factory=list)
    saw_delta: bool = False
    header_dirty: bool = False
