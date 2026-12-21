# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.services.interfaces.priority_grant_interface import (
        PriorityGrantInterface,
    )


@runtime_checkable
class PriorityGrantReaderInterface(Protocol):
    """Reads who may reorder a project's queue from the project's own reviewed
    configuration -- never from the working directory or a path the caller chooses."""

    def read(self, project: ProjectRecord) -> PriorityGrantInterface:
        """Raises `ConfigError` for a configuration that exists and cannot be read."""
        ...
