# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Keeps the worktree's `.git` file the guest cannot be allowed to rewrite.

A linked worktree's `.git` is a one-line file, `gitdir: <path>`, and it is the one path host
`git` trusts inside the worktree: rewrite it and the next host `git` call (hooks included) is
sent to a directory of the session's choosing. The container launcher mounts it read-only. Lima
mounts directories, not files, so it cannot: the guest could write it. This class records it
before the session and puts it back after the VM is gone, so no host `git` call that follows
ever reads what the session wrote. (A host `git` call that runs *during* a session still could;
gate commands run after the session ends.) The pointed-at git directory is outside the mounted
worktree, so the guest can neither read nor write it, and `git` does not work in the guest.

Both ends open the file with `O_NOFOLLOW`: a link at the path is read as nothing, and replaced.
"""

import os
import shutil
import stat
from pathlib import Path

import structlog

from vibey.infrastructure.vm.config import VmRuntimeError

logger = structlog.get_logger(__name__)


class GitlinkSeal:
    """Declared by `interfaces/vm_interfaces.py::GitlinkSealInterface`."""

    def __init__(self, path: Path, content: bytes) -> None:
        self._path = path
        self._content = content

    @property
    def path(self) -> Path:
        return self._path

    @classmethod
    def take(cls, worktree: Path) -> "GitlinkSeal":
        path = worktree / ".git"
        try:
            mode = os.lstat(path).st_mode
        except OSError as error:
            raise VmRuntimeError(
                f"{worktree} has no .git: vm isolation needs a git worktree"
            ) from error
        if not stat.S_ISREG(mode):
            raise VmRuntimeError(
                f"{path} is not a gitlink file: vm isolation runs in a linked worktree, whose "
                ".git is a file; a full clone's .git directory would be writable from the guest"
            )
        content = cls._read(path)
        if content is None:
            raise VmRuntimeError(f"{path} could not be read without following a link")
        return cls(path, content)

    @staticmethod
    def _read(path: Path) -> bytes | None:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            return None
        try:
            handle = os.fdopen(fd, "rb")
        except OSError:  # a directory: `open` allowed it, a file object will not
            os.close(fd)
            return None
        with handle:
            return handle.read()

    def restore(self) -> bool:
        if self._read(self._path) == self._content:
            return False
        logger.warning("vm_gitlink_rewritten", path=str(self._path))
        if self._path.is_dir() and not self._path.is_symlink():
            shutil.rmtree(self._path)
        elif os.path.lexists(self._path):
            os.unlink(self._path)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        with os.fdopen(os.open(self._path, flags, 0o644), "wb") as handle:
            handle.write(self._content)
        return True
