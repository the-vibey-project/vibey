# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for the writes and reads a restore needs from a target forge (#1575)."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface


@runtime_checkable
class ForgejoRestoreInterface(ForgeReaderInterface, Protocol):
    def listing(self, forge_class: str) -> tuple[list[dict[str, Any]], str]:
        """Every object of a restorable class on the target, as the forge returns it."""
        ...

    def has_branch(self, branch: str) -> tuple[bool, str]:
        """Whether the target holds the branch."""
        ...

    def has_commit(self, sha: str) -> tuple[bool, str]:
        """Whether the target holds the commit."""
        ...

    def tag_commit(self, tag: str) -> tuple[str, str]:
        """The commit the tag points at, empty when the target has no such tag."""
        ...

    def create_milestone(
        self, title: str, description: str, state: str, due_on: str | None
    ) -> tuple[bool, str]:
        """Create a milestone."""
        ...

    def create_review(self, number: int, body: str) -> tuple[str, str]:
        """Write a comment review, which approves nothing; its id."""
        ...

    def create_release(
        self, tag: str, *, title: str, body: str, draft: bool, prerelease: bool
    ) -> tuple[bool, str]:
        """Create a release, with its notes, on a tag the target holds."""
        ...
