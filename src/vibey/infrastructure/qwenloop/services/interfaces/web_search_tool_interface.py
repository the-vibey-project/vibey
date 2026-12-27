# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class WebSearchToolInterface(Protocol):
    """Protocol for model-invoked web search and fetch tool dispatch."""

    async def execute(self, name: str, arguments: Mapping[str, object]) -> dict[str, object]:
        """Execute web_search or web_fetch with model-provided arguments."""
        ...
