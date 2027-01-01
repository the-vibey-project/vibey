# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The integration branch/worktree that build.integrate merges verified work
items into, one at a time (M6 task 6.8). Reuses GitWorktreeManager's scheme
with a reserved item_id, "integration", rather than inventing a second
worktree mechanism -- it accumulates state across many merges the same way
create()/ensure() already distinguish "wipe and recreate" from "return what's
already there".

The branch is the project's own (`WorktreeNaming.integration_branch`), and so is every
item branch merged into it: `merge_item` proves the item branch's ownership record
names this project before merging, so another project's branch can never be folded
into this one's delivery."""

from __future__ import annotations

from collections.abc import Sequence
from fnmatch import fnmatchcase
from pathlib import Path

from vibey.application.engine.models.merge_outcome import MergeOutcome
from vibey.domain.engine.services.interfaces.worktree_naming_interface import (
    WorktreeNamingInterface,
)
from vibey.domain.engine.services.worktree import Worktree
from vibey.infrastructure.engine.models.worktree_error import WorktreeError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.git_branch_ownership import GitBranchOwnership
from vibey.infrastructure.engine.services.git_worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.git_branch_ownership_interface import (
    GitBranchOwnershipInterface,
)
from vibey.infrastructure.engine.services.interfaces.integration_branch_interface import (
    IntegrationBranchInterface,
)
from vibey.infrastructure.engine.services.interfaces.provenance_trailer_interface import (
    ProvenanceTrailerInterface,
)
from vibey.infrastructure.engine.services.interfaces.repository_config_guard_interface import (
    RepositoryConfigGuardInterface,
)
from vibey.infrastructure.engine.services.provenance_trailer import ProvenanceTrailer
from vibey.infrastructure.engine.services.repository_config_guard import RepositoryConfigGuard


class IntegrationBranch(IntegrationBranchInterface):
    def __init__(
        self,
        repo_root: Path,
        *,
        naming: WorktreeNamingInterface,
        executor: CommandExecutorInterface | None = None,
        guard: RepositoryConfigGuardInterface | None = None,
        ownership: GitBranchOwnershipInterface | None = None,
        trailer: ProvenanceTrailerInterface | None = None,
        generated: Sequence[str] = (),
    ) -> None:
        self._generated = tuple(generated)
        self._trailer = trailer or ProvenanceTrailer()
        self._naming = naming
        self._executor = executor or CleanGitEnvSubprocessExecutor()
        self._guard = guard if guard is not None else RepositoryConfigGuard(self._executor)
        self._ownership = (
            ownership
            if ownership is not None
            else GitBranchOwnership(repo_root, executor=self._executor)
        )
        self._worktrees = GitWorktreeManager(
            repo_root,
            naming=naming,
            executor=self._executor,
            guard=self._guard,
            ownership=self._ownership,
        )

    async def ensure(self, *, base_ref: str = "HEAD") -> Path:
        return await self._worktrees.ensure(Worktree.INTEGRATION_ITEM_ID, base_ref=base_ref)

    async def merge_item(self, item_id: str) -> MergeOutcome:
        branch = self._naming.branch(item_id)
        await self._ownership.verify(branch, self._naming.project_id)
        path = await self.ensure()
        # A merge runs the merge and filter drivers the repository's config names.
        await self._guard.check(path)
        # `--no-verify` here is NOT skipping a gate: vibey's gates run separately, in
        # SubprocessGateRunner, before an item reaches integration. It switches off hooks
        # the REPOSITORY planted -- pre-merge-commit and commit-msg -- in vibey's own
        # internal merge plumbing, where an engine could have written them from its
        # linked worktree. The executor's `core.hooksPath=/dev/null` already does; this
        # says so at the call, and holds if the executor ever changes (clean_env.py).
        # With the hooks off, the trailer one of them would add is vibey's to write.
        trailer = self._trailer.of(path)
        message = (
            ("--no-edit",) if trailer is None else ("-m", f"Merge branch '{branch}'", "-m", trailer)
        )
        # Never a fast-forward: the merge commit is what `undo_merge` takes back.
        result = await self._executor.execute(
            ("git", "-C", str(path), "merge", "--no-ff", *message, "--no-verify", branch)
        )
        if result.returncode == 0 or await self._take_generated(path, message):
            return MergeOutcome(ok=True, detail="")

        # A merge conflict leaves the worktree mid-merge; abort so the next
        # attempt (this item's repair, or the next item entirely) starts
        # from a clean state rather than compounding on top of a half-merge.
        await self._executor.execute(("git", "-C", str(path), "merge", "--abort"))
        return MergeOutcome(ok=False, detail=(result.stderr.strip() or result.stdout.strip()))

    async def _take_generated(self, path: Path, message: tuple[str, ...]) -> bool:
        """Finish a merge whose every conflict is in a generated file, keeping the item's
        copy: `gates.reconcile` writes the right one next, from the merged sources."""
        output = await self._run(path, "diff", "--name-only", "--diff-filter=U", "-z")
        conflicted = [name for name in output.split("\0") if name]
        if not conflicted or not all(
            any(fnmatchcase(name, pattern) for pattern in self._generated) for name in conflicted
        ):
            return False
        for name in conflicted:
            theirs = await self._executor.execute(
                ("git", "-C", str(path), "checkout", "--theirs", "--", name)
            )
            if theirs.returncode == 0:
                await self._run(path, "add", "--", name)
            else:  # the item deleted it
                await self._run(path, "rm", "--quiet", "--force", "--", name)
        await self._run(path, "commit", *message, "--no-verify")
        return True

    async def undo_merge(self, item_id: str) -> bool:
        """Take the item's merge back off the integration branch, when it is the commit on
        top: work that failed its checks must not be what the next item is merged onto."""
        path = await self.ensure()
        if not await self._merged_on_top(path, item_id):
            return False
        await self._run(path, "reset", "--hard", "HEAD^1")
        return True

    async def changes(self) -> frozenset[str]:
        """The paths that differ from the branch's last commit, untracked ones included."""
        path = await self.ensure()
        output = await self._run(
            path, "status", "--porcelain", "--no-renames", "--untracked-files=all", "-z"
        )
        return frozenset(entry[3:] for entry in output.split("\0") if entry)

    async def absorb(self, item_id: str, before: frozenset[str]) -> None:
        """Commit what changed since `before`, into the item's merge when that is on top."""
        changed = sorted(await self.changes() - before)
        if not changed:
            return
        path = await self.ensure()
        await self._run(path, "add", "-A", "--", *changed)
        if await self._merged_on_top(path, item_id):
            message: tuple[str, ...] = ("--amend", "--no-edit")
        else:
            trailer = self._trailer.of(path)
            message = ("-m", f"chore: reconcile after merging {item_id}")
            message += () if trailer is None else ("-m", trailer)
        await self._run(path, "commit", *message, "--no-verify")

    async def _merged_on_top(self, path: Path, item_id: str) -> bool:
        branch = self._naming.branch(item_id)
        tip = await self._run(path, "rev-parse", "--verify", f"refs/heads/{branch}")
        second = await self._executor.execute(
            ("git", "-C", str(path), "rev-parse", "--verify", "--quiet", "HEAD^2")
        )
        return second.stdout.strip() == tip.strip()

    async def _run(self, path: Path, *arguments: str) -> str:
        argv = ("git", "-C", str(path), *arguments)
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise WorktreeError(argv, result.stderr)
        return result.stdout
