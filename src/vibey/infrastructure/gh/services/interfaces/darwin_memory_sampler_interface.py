# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)


@runtime_checkable
class DarwinMemorySamplerInterface(MemorySamplerInterface, Protocol):
    """The macOS memory sampler."""
