# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ToolCallStatus:
    """Whether a model, asked through the backend's Anthropic endpoint to call a
    tool, answered with a real ``tool_use`` block. ``supported`` is None when the
    question could not be put (an HTTP error, a timeout)."""

    supported: bool | None
    detail: str
