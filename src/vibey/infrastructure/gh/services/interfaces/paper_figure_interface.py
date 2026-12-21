# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PaperFigureInterface(Protocol):
    """One figure of the paper as its ```latex fence declares it."""

    label: str
    environment: str
    caption: str
    picture: str
    fence: str
