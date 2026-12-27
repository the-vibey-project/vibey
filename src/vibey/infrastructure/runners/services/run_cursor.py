# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import cast

from vibey.infrastructure.runners.services.interfaces.run_cursor_interface import RunCursorInterface


class RunCursor(RunCursorInterface):
    """Where a run of one character class ends, remembering only the last run it read.

    Lookups for one segment of one shape never move backwards (each candidate starts
    after the one before it, and every segment's extent grows with its start), so a
    lookup inside the remembered run costs nothing and any other reads only characters
    no earlier lookup read. Each cursor therefore reads each character at most once, in
    constant memory -- unlike an index of every run in the text, which held 70 times the
    text in memory once a single prefix appeared in it.
    """

    def __init__(self, text: str, run: re.Pattern[str]) -> None:
        self._text = text
        self._run = run
        self._low = 0
        self._high = 0
        self._scanned = 0

    @property
    def scanned(self) -> int:
        return self._scanned

    def end(self, index: int) -> int:
        if self._low <= index < self._high:
            return self._high
        # `[class]*` matches at every index, so the match is never None.
        stop = cast(re.Match[str], self._run.match(self._text, index)).end()
        self._scanned += stop - index
        self._low, self._high = index, stop
        return stop
