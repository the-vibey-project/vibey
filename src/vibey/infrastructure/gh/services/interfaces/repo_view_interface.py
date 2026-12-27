# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.file_change import FileChange


@runtime_checkable
class RepoViewInterface(Protocol):
    """The repository as the selection sees it: commits, changes and test sources."""

    def head(self) -> str:
        """The commit `HEAD` names; raises `GitError`."""
        ...

    def is_dirty(self) -> bool:
        """True when tracked files differ from `HEAD` or untracked files are present."""
        ...

    def is_ancestor(self, commit: str, of: str) -> bool:
        """True when `commit` is `of` or reachable from it; False when it cannot be told."""
        ...

    def changes(self, base: str) -> list[FileChange]:
        """The files that differ between the merge base of `base` and the working tree,
        untracked files included; raises `GitError`."""
        ...

    def changed_lines(self, base: str) -> dict[str, frozenset[int]]:
        """Per file, the new-side line numbers added or modified since the merge base,
        read from `git diff -U0`; an untracked file is every line; raises `GitError`."""
        ...

    def tracked(self, *suffixes: str) -> list[str]:
        """Tracked paths ending in any of `suffixes`, repository-relative."""
        ...

    def read(self, path: str) -> str:
        """A tracked file's text; an unreadable one reads as empty (it cannot name a path)."""
        ...

    def relative(self, path: str) -> str:
        """`path` as a repository-relative, `/`-separated path; one outside the clone is
        returned as given, and so matches nothing."""
        ...

    def exists(self, path: str) -> bool:
        """True when `path` exists in the working tree (a file or a directory)."""
        ...
