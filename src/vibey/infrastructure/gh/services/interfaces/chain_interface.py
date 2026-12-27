# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class ChainInterface(Protocol):
    """The private append-only chain cursor held by the snapshot store."""

    @property
    def records(self) -> int: ...

    @property
    def head(self) -> str | None: ...

    @property
    def latest(self) -> Mapping[tuple[str, str], str]: ...
