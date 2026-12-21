# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RequirementInterface(Protocol):
    material: str

    prop: str

    minimum: float

    @property
    def name(self) -> str: ...

    @classmethod
    def parse(cls, coordinate: str, minimum: float = ...) -> RequirementInterface: ...
