# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from pathlib import Path

from vibey.capabilities.runners.models._entry import _Entry
from vibey.capabilities.runners.models.instruction_files import InstructionFiles
from vibey.capabilities.runners.models.instruction_text import InstructionText
from vibey.capabilities.runners.services.bounded_file_reader import BoundedFileReader
from vibey.capabilities.runners.services.interfaces.file_reader_interface import FileReaderInterface
from vibey.capabilities.runners.services.interfaces.instruction_file_reader_interface import (
    InstructionFileReaderInterface,
)


class InstructionFileReader(InstructionFileReaderInterface):
    """Declared by `interfaces/instruction_file_reader_interface.py`."""

    def __init__(self, reader: FileReaderInterface | None = None) -> None:
        # The default is built here, not in the signature: ruff's B008 refuses a call there.
        self._reader = reader if reader is not None else BoundedFileReader()

    def read(
        self,
        cwd: Path,
        names: Sequence[str],
        max_bytes: int,
        *,
        budget_chars: int | None = None,
    ) -> InstructionText:
        parts: list[str] = []
        inlined: list[str] = []
        named: list[str] = []
        used = 0
        for name in names:
            entry = self._entry(cwd / name, name, max_bytes)
            if entry is None:
                continue
            text, whole = entry.text, entry.whole
            joiner = len(InstructionFiles._JOINER) if parts else 0
            if whole and budget_chars is not None and used + joiner + len(text) > budget_chars:
                text, whole = InstructionFiles.OVER_BUDGET.format(name=name, size=entry.size), False
            used += joiner + len(text)
            parts.append(text)
            (inlined if whole else named).append(name)
        return InstructionText(InstructionFiles._JOINER.join(parts), tuple(inlined), tuple(named))

    def _entry(self, path: Path, name: str, max_bytes: int) -> _Entry | None:
        """The file's block (whole), a line naming it, or `None` when it is missing."""
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return None
        except OSError:
            return _Entry(InstructionFiles.UNOPENABLE.format(name=name), False)
        if stat.S_ISLNK(mode):
            return _Entry(InstructionFiles.SYMLINK.format(name=name), False)
        if not stat.S_ISREG(mode):
            return _Entry(InstructionFiles.NOT_REGULAR.format(name=name), False)
        try:
            # Opened without following a final symlink and refused unless regular, so a file
            # swapped in after the check above is never read through.
            descriptor = self._reader.open_regular(path)
        except OSError:
            return _Entry(InstructionFiles.UNOPENABLE.format(name=name), False)
        with os.fdopen(descriptor, "rb") as handle:
            data = handle.read(max_bytes + 1)
            size = os.fstat(handle.fileno()).st_size
        if len(data) > max_bytes:
            return _Entry(
                InstructionFiles.OVER_CAP.format(name=name, size=size, max_bytes=max_bytes), False
            )
        try:
            body = data.decode("utf-8")
        except UnicodeDecodeError:
            return _Entry(InstructionFiles.NOT_UTF8.format(name=name), False)
        return _Entry(f"{InstructionFiles.HEADING.format(name=name)}\n\n{body}", True, size)
