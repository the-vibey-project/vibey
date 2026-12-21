# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HostMemorySamplerInterface(Protocol):
    """What the hardware charges right now: wired memory, free share, swap counters."""

    def sample(self) -> Any:
        """One `HostSample`."""
        ...
