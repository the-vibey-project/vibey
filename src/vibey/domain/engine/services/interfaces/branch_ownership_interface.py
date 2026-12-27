# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class BranchOwnershipInterface(Protocol):
    """What a repository records about who created one BUILD branch, and from where."""

    branch: str

    project_id: str | None

    base: str | None

    def verify(self, project_id: UUID) -> str:
        """The recorded base commit when the record names `project_id` and a base. Raises
        `ForeignBranchRefused` otherwise."""
        ...
