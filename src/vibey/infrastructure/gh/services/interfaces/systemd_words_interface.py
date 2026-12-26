# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SystemdWords` offers: interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SystemdWordsInterface(Protocol):
    def text(self, value: str) -> str: ...

    def environment(self, value: str) -> str: ...

    def argument(self, value: str) -> str: ...
