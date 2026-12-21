# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class FitLoopInterface(Protocol):
    @staticmethod
    def default_journal(self) -> Path: ...

    def replay(self) -> Sequence[object]: ...

    def observe(self, *args: object, **kwargs: object) -> object: ...

    @property
    def estimate(self, *args: object, **kwargs: object) -> object: ...

    @property
    def decisions(self) -> Sequence[object]: ...

    def admit(self) -> object: ...

    def recommendation(self) -> object: ...
