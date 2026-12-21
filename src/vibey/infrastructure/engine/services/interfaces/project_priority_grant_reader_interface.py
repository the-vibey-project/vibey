# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.priority_grant_reader_interface import (
    PriorityGrantReaderInterface,
)


@runtime_checkable
class ProjectPriorityGrantReaderInterface(PriorityGrantReaderInterface, Protocol):
    """Reads a project's grant from `<repo_path>/vibey.toml`, and nowhere else."""
