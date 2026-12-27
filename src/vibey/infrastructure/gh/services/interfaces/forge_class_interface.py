# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ForgeClassInterface(Protocol):
    name: str

    native_class: str

    endpoint: str

    id_field: str

    since: bool

    cursor: bool

    redact: tuple[str, ...]

    @classmethod
    def named(cls, name: str) -> ForgeClassInterface: ...
