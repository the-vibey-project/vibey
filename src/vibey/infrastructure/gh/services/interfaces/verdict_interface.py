# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class VerdictInterface(Protocol):
    number: int

    title: str

    author: str

    reason: str | None

    held_for_review: bool

    restackable: bool

    @property
    def ready(self) -> bool: ...
