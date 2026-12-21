# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class EngineAffordancesInterface(Protocol):
    """What a person can hand a loop besides its plan; `None` is unknown."""

    images: bool | None

    files: bool | None

    paste_text: bool | None

    paste_images: bool | None

    plugins: object

    mcp: bool | None

    skills: bool | None

    web_search: bool | None

    evidence: Mapping[str, str]

    def full_access_gaps(self) -> tuple[str, ...]:
        """The capabilities of skills, plugins (Claude's own plugins or vibey's bundle), MCP
        and web search not shown to be granted."""
        ...
