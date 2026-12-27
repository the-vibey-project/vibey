# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path
from typing import BinaryIO, TextIO

from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.models.worktree_files import WorktreeFiles
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.interfaces.refusing_reads_interface import (
    RefusingReadsInterface,
)


class RefusingReads(RefusingReadsInterface):
    """`ContainedFiles` for a caller that must go on when a file is untrusted.

    A read the guard refuses is reported (`session_file_untrusted`) and answered as if the file
    were absent, so a session that plants a link gets the same outcome as one that wrote nothing
    (a missing summary, no events) and never an exception in the host's shutdown path. A write
    the guard refuses still raises: the host does not carry on having failed to write what the
    session was to be handed. Declared by `WorktreeFilesInterface`."""

    def __init__(self, inner: ContainedFiles) -> None:
        self._inner = inner

    def _refused(self, path: Path, error: UntrustedPathError) -> None:
        WorktreeFiles.logger.warning("session_file_untrusted", path=str(path), reason=str(error))

    def read_text(self, path: Path, *, errors: str = "strict") -> str | None:
        try:
            return self._inner.read_text(path, errors=errors)
        except UntrustedPathError as error:
            self._refused(path, error)
            return None

    def open_read(self, path: Path) -> BinaryIO | None:
        try:
            return self._inner.open_read(path)
        except UntrustedPathError as error:
            self._refused(path, error)
            return None

    def size(self, path: Path) -> int | None:
        try:
            return self._inner.size(path)
        except UntrustedPathError as error:
            self._refused(path, error)
            return None

    def write_text(self, path: Path, text: str, *, exclusive: bool = False) -> None:
        self._inner.write_text(path, text, exclusive=exclusive)

    def open_write(self, path: Path) -> TextIO:
        return self._inner.open_write(path)
