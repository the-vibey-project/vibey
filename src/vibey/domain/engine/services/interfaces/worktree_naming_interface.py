# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for naming a project's BUILD worktrees and branches, and for the record
that ties a branch to the project that created it (`domain/worktree.py`, ADR-0008).
Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class WorktreeNamingInterface(Protocol):
    """Where one project's BUILD worktrees live and what their branches are called, for
    one cycle. Pure: the same project and cycle always name the same things."""

    project_id: UUID

    cycle: int

    @property
    def scope(self) -> str:
        """The project's short token in names: the first eight hex digits of its id."""
        ...

    @property
    def managed_root(self) -> str:
        """The directory, relative to the repository, holding this cycle's worktrees."""
        ...

    @property
    def integration_branch(self) -> str:
        """The branch `build.integrate` merges this cycle's items into."""
        ...

    def worktree_subpath(self, item_id: str) -> str:
        """An item's worktree, relative to the repository. Raises ValueError for an
        invalid item id."""
        ...

    def branch(self, item_id: str) -> str:
        """An item's branch. Raises ValueError for an invalid item id."""
        ...

    def legacy_branch(self, item_id: str) -> str:
        """The cycle-keyed name the item's branch had before names carried the project.
        Never created, never adopted: only recognised, so an old job's recorded base can
        be read as this project's integration branch."""
        ...

    def resolve_base(self, ref: str) -> str:
        """The base an item branch is cut from: `ref`, except the pre-scoping cycle-keyed
        integration branch, which reads as this project's own."""
        ...

    def is_managed(self, ref: str) -> bool:
        """Whether `ref` is in the namespace vibey names its BUILD branches in, and so
        must be proved this project's before it is used."""
        ...
