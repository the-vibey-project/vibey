# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)

if TYPE_CHECKING:
    pass


class TextFileReader(TextFileReaderInterface):
    """Reads a file the kernel writes, or says it could not be read.

    Nothing here interprets the contents; that belongs to whichever sampler asked. An
    unreadable file is `None` rather than an empty string, because "this machine has no
    such file" and "this file is empty" lead to different verdicts.
    """

    def read(self, path: str) -> str | None:
        try:
            with open(path, encoding="utf-8") as handle:
                return handle.read()
        except OSError:
            return None
