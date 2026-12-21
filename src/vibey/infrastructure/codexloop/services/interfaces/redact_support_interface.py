# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RedactSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RedactSupportInterface(Protocol):
    @staticmethod
    def redact_string(value: str) -> str: ...

    @staticmethod
    def redact(value: Any) -> Any:
        """Recursively redact secret keys and credential-shaped substrings."""
        ...
