# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import errno
import os
import stat
from pathlib import Path
from typing import BinaryIO, TextIO, cast

from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.models.worktree_files import WorktreeFiles
from vibey.infrastructure.engine.services.interfaces.contained_files_interface import (
    ContainedFilesInterface,
)


class ContainedFiles(ContainedFilesInterface):
    """Declared by `interfaces/worktree_files_interface.py::WorktreeFilesInterface`."""

    def __init__(self, root: Path) -> None:
        self._root = Path(os.path.abspath(root))

    def _parts(self, path: Path) -> tuple[str, ...]:
        try:
            relative = Path(os.path.abspath(path)).relative_to(self._root)
        except ValueError:
            raise UntrustedPathError(f"{path} is outside the worktree {self._root}") from None
        if not relative.parts:
            raise UntrustedPathError(f"{path} is the worktree itself, not a file in it")
        return relative.parts

    def _parent(self, parts: tuple[str, ...], *, create: bool) -> int | None:
        """A descriptor for the directory holding the leaf, or None when it is missing. The
        caller closes it. A link anywhere on the way raises."""
        descriptor = os.open(self._root, WorktreeFiles._DIR)
        try:
            for part in parts[:-1]:
                try:
                    nxt = self._enter(descriptor, part, create=create)
                except FileNotFoundError:
                    os.close(descriptor)
                    return None
                os.close(descriptor)
                descriptor = nxt
        except BaseException:
            os.close(descriptor)
            raise
        return descriptor

    @staticmethod
    def _enter(descriptor: int, part: str, *, create: bool) -> int:
        try:
            return os.open(part, WorktreeFiles._DIR, dir_fd=descriptor)
        except FileNotFoundError:
            if not create:
                raise
            os.mkdir(part, 0o755, dir_fd=descriptor)
            return os.open(part, WorktreeFiles._DIR, dir_fd=descriptor)
        except OSError as error:
            if error.errno in (errno.ELOOP, errno.ENOTDIR):
                raise UntrustedPathError(f"{part!r} is a link or not a directory") from None
            raise

    def _open(self, path: Path, flags: int, *, create: bool = False) -> int | None:
        parts = self._parts(path)
        parent = self._parent(parts, create=create)
        if parent is None:
            return None
        try:
            descriptor = os.open(
                parts[-1], flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o644, dir_fd=parent
            )
        except FileNotFoundError:
            return None
        except OSError as error:
            if error.errno in (errno.ELOOP, errno.EMLINK):
                raise UntrustedPathError(f"{path} is a symlink") from None
            raise
        finally:
            os.close(parent)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            os.close(descriptor)
            raise UntrustedPathError(f"{path} is not a regular file")
        return descriptor

    def read_text(self, path: Path, *, errors: str = "strict") -> str | None:
        descriptor = self._open(path, os.O_RDONLY)
        if descriptor is None:
            return None
        with os.fdopen(descriptor, "rb") as handle:
            return handle.read().decode("utf-8", errors=errors)

    def open_read(self, path: Path) -> BinaryIO | None:
        descriptor = self._open(path, os.O_RDONLY)
        return None if descriptor is None else cast(BinaryIO, os.fdopen(descriptor, "rb"))

    def size(self, path: Path) -> int | None:
        descriptor = self._open(path, os.O_RDONLY)
        if descriptor is None:
            return None
        try:
            return os.fstat(descriptor).st_size
        finally:
            os.close(descriptor)

    def _create(self, path: Path, flags: int) -> int:
        descriptor = self._open(path, os.O_WRONLY | os.O_CREAT | flags, create=True)
        if descriptor is None:
            # The session removed a directory between the `mkdir` and the open: a write the
            # host was to make did not happen, which is an error, never a silent skip.
            raise FileNotFoundError(f"{path} vanished while it was being created")
        return descriptor

    def write_text(self, path: Path, text: str, *, exclusive: bool = False) -> None:
        descriptor = self._create(path, os.O_EXCL if exclusive else os.O_TRUNC)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)

    def open_write(self, path: Path) -> TextIO:
        return os.fdopen(self._create(path, os.O_TRUNC), "w", encoding="utf-8")
