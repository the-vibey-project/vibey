# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Choosing the port a managed server listens on."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopbackPortAllocatorInterface(Protocol):
    def free_port(self) -> int:
        """A loopback port nothing is listening on right now."""
        ...
