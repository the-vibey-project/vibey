# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GapInterface(Protocol):
    stage: str

    material: str

    prop: str

    minimum: float

    value: float | None

    source: str

    @property
    def name(self) -> str: ...

    @property
    def verdict(self) -> str: ...

    def describe(self) -> str: ...
