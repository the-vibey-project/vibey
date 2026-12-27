# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalDumpSource` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.dump_source_interface import DumpSourceInterface


@runtime_checkable
class LocalDumpSourceInterface(DumpSourceInterface, Protocol):
    """A `DumpSourceInterface` over one file on this machine."""
