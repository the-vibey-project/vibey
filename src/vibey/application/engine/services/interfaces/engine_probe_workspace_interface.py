# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class EngineProbeWorkspaceInterface(Protocol):
    def prepare(self) -> str:
        """The private, empty directory the probe runs in, made ready now (called before
        every probe: what was planted since the last one is not trusted)."""
        ...
