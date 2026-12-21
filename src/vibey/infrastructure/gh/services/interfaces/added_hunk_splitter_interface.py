# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AddedHunkSplitterInterface(Protocol):
    """Splits a hunk that only adds lines -- a new file's, or an insertion -- at line
    boundaries, so a hunk larger than one part can still be reviewed whole across parts."""

    def added_only(self, hunk: str) -> bool:
        """Whether `hunk` (its `@@` header and its body) only adds lines, and its header
        agrees: no old lines, and exactly as many new lines as the body adds. A hunk with a
        context or removed line is never split -- the model must see a changed region whole."""
        ...

    def pieces(self, header: str, hunk: str, budget: int, where: str) -> list[str] | None:
        """`hunk` as consecutive pieces, each a hunk of its own with a synthesized `@@`
        header that numbers its new-side lines truly and says which piece of how many it
        is, and each at most `budget` characters with the file's `header` before it. None
        when `hunk` is not `added_only`, so the caller refuses it as before. Raises
        `ReviewRefused` when one line cannot fit a part alone: a line is never cut."""
        ...
