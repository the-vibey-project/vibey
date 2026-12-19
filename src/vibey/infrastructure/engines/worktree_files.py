# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Files the host reads and writes in a worktree that a container session can write.

At `container` isolation the engine runs in a container with the worktree mounted read-write,
so every file the host then reads from it (`events.jsonl`, `meta.json`, `stop-summary.md`,
`snapshots/latest.json`) and every directory it writes into (the plan, the inbox, the
diagnostics) is the session's to shape. A session that replaces one with a symlink to a host
path would make the host read that path as the engine's answer, or write into it.

`ContainedFiles` therefore never lets the kernel follow a link inside the worktree. It opens the
worktree root, then each path component relative to the one before (`openat`) with
`O_NOFOLLOW`, so a link at any depth is refused and nothing can be swapped between a check and
the open. A path outside the worktree, a symlink, and anything that is not a regular file is an
`UntrustedPathError`. `PlainFiles` is the same interface over ordinary paths, for worktree
isolation, where the engine runs as the worker's own user and a link grants it nothing new.
"""

import errno
import os
import stat
from pathlib import Path
from typing import BinaryIO, TextIO, cast

import structlog

logger = structlog.get_logger(__name__)


class UntrustedPathError(OSError):
    """A path the session could have redirected: a link, a non-file, or outside the worktree."""


_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)


class ContainedFiles:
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
        descriptor = os.open(self._root, _DIR)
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
            return os.open(part, _DIR, dir_fd=descriptor)
        except FileNotFoundError:
            if not create:
                raise
            os.mkdir(part, 0o755, dir_fd=descriptor)
            return os.open(part, _DIR, dir_fd=descriptor)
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


class RefusingReads:
    """`ContainedFiles` for a caller that must go on when a file is untrusted.

    A read the guard refuses is reported (`session_file_untrusted`) and answered as if the file
    were absent, so a session that plants a link gets the same outcome as one that wrote nothing
    (a missing summary, no events) and never an exception in the host's shutdown path. A write
    the guard refuses still raises: the host does not carry on having failed to write what the
    session was to be handed. Declared by `WorktreeFilesInterface`."""

    def __init__(self, inner: ContainedFiles) -> None:
        self._inner = inner

    def _refused(self, path: Path, error: UntrustedPathError) -> None:
        logger.warning("session_file_untrusted", path=str(path), reason=str(error))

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


class PlainFiles:
    """The same operations over ordinary paths. Declared by `WorktreeFilesInterface`."""

    def read_text(self, path: Path, *, errors: str = "strict") -> str | None:
        return path.read_text(encoding="utf-8", errors=errors) if path.exists() else None

    def open_read(self, path: Path) -> BinaryIO | None:
        return path.open("rb") if path.exists() else None

    def size(self, path: Path) -> int | None:
        return path.stat().st_size if path.exists() else None

    def write_text(self, path: Path, text: str, *, exclusive: bool = False) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x" if exclusive else "w", encoding="utf-8") as handle:
            handle.write(text)

    def open_write(self, path: Path) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        return path.open("w", encoding="utf-8")
