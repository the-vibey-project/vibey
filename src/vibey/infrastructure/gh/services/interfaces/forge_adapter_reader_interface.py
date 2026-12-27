# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface


@runtime_checkable
class ForgeAdapterReaderInterface(ForgeReaderInterface, Protocol):
    """Reads snapshot artifacts through a forge-neutral adapter."""
