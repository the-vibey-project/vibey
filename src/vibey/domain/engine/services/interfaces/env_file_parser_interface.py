# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class EnvFileParserInterface(Protocol):
    """Reads a supervisor environment file. Pure."""

    def parse(self, text: str) -> dict[str, str]:
        """Every `KEY=VALUE`, in file order, a later key winning. Raises ValueError
        naming the line number, never its content, on a line that is not one."""
        ...
