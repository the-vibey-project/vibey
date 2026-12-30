# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from vibey.domain.engine.models.router_file import RouterFile
from vibey.domain.engine.services.provision import Provision
from vibey.infrastructure.engine.models.checkpoint import Checkpoint
from vibey.infrastructure.engine.models.git_checkpoint_error import GitCheckpointError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.git_branch_ownership import GitBranchOwnership
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.git_checkpoint_interface import (
    GitCheckpointInterface,
)
from vibey.infrastructure.engine.services.interfaces.repository_config_guard_interface import (
    RepositoryConfigGuardInterface,
)
from vibey.infrastructure.engine.services.repository_config_guard import RepositoryConfigGuard
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


class GitCheckpoint(GitCheckpointInterface):
    """Declared by `interfaces/git_checkpoint_interface.py`."""

    _COMMIT_ID: Final = re.compile(r"[0-9a-f]{40,64}")

    def __init__(
        self,
        executor: CommandExecutorInterface | None = None,
        guard: RepositoryConfigGuardInterface | None = None,
    ) -> None:
        self._executor = executor or CleanGitEnvSubprocessExecutor()
        self._guard = guard if guard is not None else RepositoryConfigGuard(self._executor)

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        where = ("git", "-C", str(worktree_path))
        # Fails here, by name, when this is no work tree at all.
        await self._run((*where, "rev-parse", "--git-dir"))
        # `add` runs the clean filters the repository's config names, and an engine can
        # write that config from its linked worktree.
        await self._guard.check(worktree_path)
        await self._restore_routers(worktree_path)
        await self._run((*where, "add", "--all"))
        staged = await self._executor.execute((*where, "diff", "--cached", "--quiet"))
        if staged.returncode == 0:
            return None
        # --no-verify: this is vibey's own record of a run on the item's worktree branch,
        # never a protected branch; the item's checks run next as build.verify (12.d).
        await self._run(
            (
                *where,
                *Checkpoint._IDENTITY,
                "commit",
                "--no-verify",
                "-m",
                self._signed(worktree_path, message),
            )
        )
        return (await self._run((*where, "rev-parse", "HEAD"))).strip()

    @staticmethod
    def _signed(worktree_path: Path, message: str) -> str:
        """`message` with the provenance trailer the repository declares in
        `.vibey-gh.toml`. Its hooks do not run here, so vibey adds the line itself."""
        if not (worktree_path / ".vibey-gh.toml").is_file():
            return message
        try:
            trailer = InfrastructureGhConfig.load_config(root=worktree_path).trailer
        except (OSError, ValueError):
            return message
        return f"{message}\n\n{trailer}"

    async def untracked(self, worktree_path: Path) -> tuple[str, ...]:
        await self._guard.check(worktree_path)
        listing = await self._run(
            ("git", "-C", str(worktree_path), "ls-files", "--others", "--exclude-standard", "-z")
        )
        return tuple(name for name in listing.split("\0") if name)

    async def discard(self, worktree_path: Path, paths: Sequence[str]) -> None:
        if not paths:
            return
        await self._guard.check(worktree_path)
        # `clean` removes only untracked files, and does not follow a link out of the tree.
        literal = (f":(literal){path}" for path in paths)
        await self._run(("git", "-C", str(worktree_path), "clean", "-f", "-q", "--", *literal))

    async def changes(self, worktree_path: Path) -> tuple[str, ...] | None:
        listing = await self._since_base(worktree_path, "--name-only", "-z")
        return None if listing is None else tuple(name for name in listing.split("\0") if name)

    async def diff(self, worktree_path: Path) -> str | None:
        return await self._since_base(worktree_path)

    async def _since_base(self, worktree_path: Path, *form: str) -> str | None:
        base = await self._base(worktree_path)
        if base is None:
            return None
        where = ("git", "-C", str(worktree_path))
        # No external diff or textconv program: both are named by the repository.
        return await self._run(
            (*where, "diff", "--no-ext-diff", "--no-textconv", *form, base, "HEAD", "--")
        )

    async def _base(self, worktree_path: Path) -> str | None:
        """The commit the worktree's branch was cut from, as `GitBranchOwnership` recorded
        it. Only a commit id is believed: the config is writable from the worktree."""
        where = ("git", "-C", str(worktree_path))
        branch = await self._executor.execute((*where, "symbolic-ref", "--short", "HEAD"))
        if branch.returncode != 0:
            return None
        key = f"branch.{branch.stdout.strip()}.{GitBranchOwnership.BASE_KEY}"
        recorded = await self._executor.execute((*where, "config", "--get", key))
        value = recorded.stdout.strip()
        if recorded.returncode != 0 or not GitCheckpoint._COMMIT_ID.fullmatch(value):
            return None
        return value

    async def _restore_routers(self, worktree_path: Path) -> None:
        """Takes vibey's own block back out of every tracked router file, including one a
        session's save point already committed, so provisioning never reaches the branch."""
        where = ("git", "-C", str(worktree_path))
        base = await self._base(worktree_path) or "HEAD"
        files = ContainedFiles(worktree_path)
        for router in RouterFile:
            name, path = router.value, worktree_path / router.value
            # A link is the repository's own arrangement; its target is handled, or is
            # not ours to write.
            if path.is_symlink():
                continue
            tracked = await self._executor.execute(
                (*where, "ls-files", "--error-unmatch", "--", name)
            )
            if tracked.returncode != 0:
                continue
            current = files.read_text(path, errors="surrogateescape")
            if current is None or Provision.BEGIN_MARKER not in current:
                continue
            shown = await self._executor.execute((*where, "show", f"{base}:{name}"))
            restored = Provision.restore_router(
                current, shown.stdout if shown.returncode == 0 else None
            )
            if restored is None:
                path.unlink()
            elif restored != current:
                files.write_text(path, restored)

    async def _run(self, argv: tuple[str, ...]) -> str:
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise GitCheckpointError(f"{' '.join(argv[3:])}: {result.stderr.strip()}")
        return str(result.stdout)
