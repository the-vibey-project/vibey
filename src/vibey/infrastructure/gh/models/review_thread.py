# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewThread:
    """One unresolved inline review thread, reduced to what a refusal has to name.

    A thread is unactionable as a number. Somebody deciding whether to orphan four of them
    needs to know whose they are and what they said, and the four fields here are the ones
    that fit on a line each.
    """

    author: str
    path: str
    # A string, not an int: an already-outdated thread has no current line and answers with
    # the line it was written against, and a thread on a deleted file has neither.
    line: str
    excerpt: str
