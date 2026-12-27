# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class FeaturesConfigInterface(Protocol):
    gptossloop: bool

    qwenloop: bool

    claudeloop_local: bool

    def enables(self, engine: str) -> bool: ...
