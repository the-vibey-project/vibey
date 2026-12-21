# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.diff_part import DiffPart


@runtime_checkable
class DiffChunkerInterface(Protocol):
    """Splits a unified diff into parts a model can review whole: by file, then by hunk."""

    @property
    def split_added_hunks(self) -> bool:
        """Whether a hunk that only adds lines and is too large for one part is split at
        line boundaries (`AddedHunkSplitterInterface`) rather than refused."""
        ...

    def sections(self, diff: str) -> list[tuple[str, str]]:
        """`(path, text)` for each file in `diff`, in order. Text before the first file
        header travels with the first file; a diff with no file header is one section with
        no path."""
        ...

    def parts(self, diff: str, budget: int) -> Sequence[DiffPart]:
        """Each file whole when it fits `budget` characters, else split between its hunks
        with its header repeated before each run. A file with no hunk boundary, or one hunk
        with its header, larger than `budget` is refused (`ReviewRefused`) -- never cut --
        except, with `split_added_hunks`, a hunk that only adds lines, which is split at
        line boundaries into labelled pieces; one line too large alone is still refused."""
        ...

    def chunks(self, diff: str, budget: int) -> Sequence[DiffPart]:
        """`parts`, packed in order into as few runs of at most `budget` characters as
        they fit in."""
        ...
