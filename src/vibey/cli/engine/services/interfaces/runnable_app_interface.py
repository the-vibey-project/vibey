# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one thing `vibey watch` asks of the screen it composes."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnableAppInterface(Protocol):
    async def run_async(self) -> object:
        """Take over the terminal until the person leaves."""
        ...
