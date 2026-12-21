# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from pathlib import Path
from typing import Self


class DirectoryLock:
    """A `mkdir` lock shared with shell tooling: held while the directory exists."""

    def __init__(
        self,
        path: Path,
        *,
        poll_s: float = 20.0,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = lambda line: None,
    ) -> None:
        self.path = path
        self._poll_s = poll_s
        self._sleep = sleep
        self._log = log

    def __enter__(self) -> Self:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        said = False
        while True:
            try:
                self.path.mkdir()
                return self
            except FileExistsError:
                if not said:
                    self._log(f"waiting for {self.path}, held by another measurement or storm")
                    said = True
                self._sleep(self._poll_s)

    def __exit__(self, *exc: object) -> None:
        with contextlib.suppress(OSError):
            self.path.rmdir()
