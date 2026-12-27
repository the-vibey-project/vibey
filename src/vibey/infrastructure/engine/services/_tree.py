# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import errno
import os
import stat
import tempfile
from pathlib import Path
from typing import cast

from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.services.interfaces.tree_interface import TreeInterface


class _Tree(TreeInterface):
    """Reads and writes below one root, refusing a link on any path component."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _locate(self, parts: tuple[str, ...], *, create: bool) -> Path | None:
        current = self._root
        for part in parts[:-1]:
            current = current / part
            try:
                mode = os.lstat(current).st_mode
            except FileNotFoundError:
                if not create:
                    return None
                current.mkdir(mode=0o755)
                continue
            if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
                raise UntrustedPathError(f"{current} is a link or not a directory")
        return current / parts[-1]

    def read(self, *parts: str) -> bytes | None:
        path = self._locate(parts, create=False)
        if path is None:
            return None
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
        except FileNotFoundError:
            return None
        except OSError as error:
            if error.errno == errno.ELOOP:
                raise UntrustedPathError(f"{path} is a link") from None
            raise
        with os.fdopen(descriptor, "rb") as handle:
            return handle.read()

    def names(self, *parts: str) -> tuple[str, ...]:
        """The entries of one directory, or none when it does not exist. A link on the way
        is refused, like everywhere else in this tree."""
        directory = self._locate(parts, create=False)
        if directory is None:
            return ()
        try:
            mode = os.lstat(directory).st_mode
        except FileNotFoundError:
            return ()
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise UntrustedPathError(f"{directory} is a link or not a directory")
        return tuple(sorted(os.listdir(directory)))

    def write(self, data: bytes, *parts: str) -> None:
        path = cast(Path, self._locate(parts, create=True))  # create=True always yields a path
        descriptor, temp = tempfile.mkstemp(dir=path.parent, prefix=".media-")
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
            os.replace(temp, path)
        except BaseException:
            Path(temp).unlink(missing_ok=True)
            raise
