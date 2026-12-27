# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class McpScope(StrEnum):
    """What `vibey mcp` serves other than the agent's tools."""

    WEB = "web"
    """Only `vibey_search` and `vibey_fetch`, as an engine session's own web-only principal."""
