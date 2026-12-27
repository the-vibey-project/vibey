# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey projects`.

Mirrors `vibey/cli/projects.py` (ADR-0016). Interfaces declare; they never consume. The types
the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord


@runtime_checkable
class ProjectsPresenterInterface(Protocol):
    """Renders the project list: for a person first, a program second. `open_gates` counts
    each project's unanswered gates; a project it does not name has none."""

    def projects(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> list[str]:
        """A small table, newest project first, or one line saying how to make one."""
        ...

    def projects_json(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> str:
        """A JSON array, newest first, with the keys a client reads."""
        ...
