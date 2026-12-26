# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What a test run reads, as one digest (sub-doctrine 8.e, ADR-0045 section 5, issue #451)."""

import hashlib
import os
import uuid
from pathlib import Path

from vibey.infrastructure.engine.models.working_tree_digest_error import WorkingTreeDigestError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.working_tree_digest_interface import (
    WorkingTreeDigestInterface,
)


class WorkingTreeDigest(WorkingTreeDigestInterface):
    """The digest of what `git add -A` would record: the index, plus each modified, deleted and
    untracked-but-not-ignored path. Nothing is written to `.git`, and the real index is never
    touched, so it is safe inside a hook. git runs with no `GIT_*` of the caller's.
    """

    def __init__(
        self,
        executor: CommandExecutorInterface | None = None,
        *,
        exclude: tuple[str, ...] = (".hypothesis/",),
        batch_size: int = 200,
    ) -> None:
        self._executor = executor or CleanGitEnvSubprocessExecutor()
        self._exclude = exclude
        self._batch_size = batch_size

    async def digest(self, cwd: Path) -> str:
        """`wt1:<sha256>`, or a unique `untracked:` value outside a work tree (never reused)."""
        found = await self._executor.execute(
            ("git", "-C", str(cwd), "rev-parse", "--show-toplevel")
        )
        if found.returncode != 0:
            return "untracked:" + uuid.uuid4().hex
        top = Path(found.stdout.strip())
        pathspec = (".", *(f":(exclude){path}" for path in self._exclude))
        entries = self._index(await self._git(top, "ls-files", "-s", "-z", "--", *pathspec))
        changed = await self._git(
            top, "ls-files", "-z", "-m", "-d", "-o", "--exclude-standard", "--", *pathspec
        )
        await self._apply(top, dict.fromkeys(p for p in changed.split("\0") if p), entries)
        lines = sorted(f"{mode} {blob}\t{path}" for path, (mode, blob) in entries.items())
        return "wt1:" + hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()

    async def _git(self, top: Path, *args: str) -> str:
        done = await self._executor.execute(("git", "-C", str(top), *args))
        if done.returncode != 0:
            raise WorkingTreeDigestError(f"git {args[0]} failed: {done.stderr.strip()}")
        return done.stdout

    @staticmethod
    def _index(listing: str) -> dict[str, tuple[str, str]]:
        entries: dict[str, tuple[str, str]] = {}
        for record in listing.split("\0"):
            if not record:
                continue
            meta, path = record.split("\t", 1)
            mode, blob, stage = meta.split(" ")
            if stage == "0":
                entries[path] = (mode, blob)
            else:
                entries[f"{path}\x00{stage}"] = (mode, f"{blob}:{stage}")
        return entries

    async def _apply(
        self, top: Path, paths: dict[str, None], entries: dict[str, tuple[str, str]]
    ) -> None:
        to_hash: list[str] = []
        for path in paths:
            target = top / path
            if not os.path.lexists(target):
                entries.pop(path, None)
            elif path.endswith("/"):
                continue  # a nested repository
            elif target.is_symlink():
                link = os.fsencode(os.readlink(target))
                entries[path] = ("120000", "link:" + hashlib.sha256(link).hexdigest())
            else:
                to_hash.append(path)
        for start in range(0, len(to_hash), self._batch_size):
            batch = to_hash[start : start + self._batch_size]
            ids = (await self._git(top, "hash-object", "--", *batch)).split()
            for path, blob in zip(batch, ids, strict=True):
                mode = "100755" if os.access(top / path, os.X_OK) else "100644"
                entries[path] = (mode, blob)
