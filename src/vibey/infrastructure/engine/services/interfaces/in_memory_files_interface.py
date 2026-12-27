# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory file storage seam.

Mirrors `vibey/infrastructure/files/in_memory.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface


@runtime_checkable
class InMemoryFilesInterface(FilesPortInterface, Protocol):
    """The in-memory implementation of the Files port."""
