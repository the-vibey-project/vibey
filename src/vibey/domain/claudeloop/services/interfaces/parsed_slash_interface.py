# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ParsedSlash` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ParsedSlashInterface(Protocol):
    @staticmethod
    def parse_slash(text: str) -> ParsedSlashInterface: ...

    @staticmethod
    def slash_to_prompt(parsed: ParsedSlashInterface) -> str:
        """Materialize a slash command as an operator prompt injection."""
        ...
