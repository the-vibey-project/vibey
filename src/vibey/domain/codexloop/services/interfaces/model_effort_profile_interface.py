# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelEffortProfile` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ModelEffortProfileInterface(Protocol):
    @classmethod
    def low(cls, model: str) -> ModelEffortProfileInterface: ...

    @classmethod
    def medium(cls, model: str) -> ModelEffortProfileInterface: ...

    @classmethod
    def high(cls, model: str) -> ModelEffortProfileInterface: ...
