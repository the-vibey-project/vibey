# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.branch_facts import BranchFacts
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.decision import Decision
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.reconcile_interface import ReconcileInterface
from vibey.infrastructure.gh.services.interfaces.subprocess_git_runner_interface import (
    SubprocessGitRunnerInterface,
)
from vibey.infrastructure.gh.services.subprocess_git_runner import SubprocessGitRunner


class Reconcile(ReconcileInterface):
    """Reconcile open topic branches after the integration branch is rewritten.

    Realign converges the integration branch onto the release branch with a lease-protected
    force update, because a rebase-merged release branch holds rewritten copies of the same
    commits. That is correct and deliberate — but it strands every topic branch that was cut
    from a commit the rewrite replaced. Such a branch still carries the old copy, so Git sees
    the same change on two divergent lines and reports a conflict for work that is already
    upstream. Nothing about that conflict is real, and no contributor caused it.

    This module decides what to do about each stranded branch, and the decision turns on one
    question: does the branch carry anything that is not already upstream? `git cherry`
    answers it by patch identity rather than by SHA, which is exactly the distinction the
    rewrite destroys.

    * **Nothing unique** — the branch is now a pure duplicate of history that already landed.
      Its pull request is closed with an explanation and the branch is deleted.
    * **Unique work, automation-owned** — rebased onto the new tip. Rebase drops the
      patch-identical commits on its own, leaving only the real work.
    * **Unique work, anyone else's** — left exactly as it is. A human's in-progress branch is
      not this automation's to rewrite; it gets a comment explaining what happened instead.

    A fork branch is never touched in any case, and no permanent branch can reach a mutating
    path: `deletable` and `rebasable` both refuse them by name.
    """

    REBASE = "rebase"

    UPDATE = "update"

    CLOSE = "close"

    LEAVE = "leave"

    @staticmethod
    def permanent_branches(cfg: GhConfig) -> set[str]:
        """Configured names plus the literal defaults, denied independently as defence."""
        return {cfg.integration_branch, cfg.release_branch, "develop", "main"}

    @staticmethod
    def _unsafe(branch: str) -> bool:
        return not branch or branch.startswith("-") or ":" in branch or ".." in branch

    @staticmethod
    def deletable(branch: str, cfg: GhConfig, *, fork: bool = False) -> bool:
        """Whether this ref may ever be deleted. Permanent branches never qualify."""
        return not (
            Reconcile._unsafe(branch) or fork or branch in Reconcile.permanent_branches(cfg)
        )

    @staticmethod
    def rebasable(branch: str, cfg: GhConfig, *, fork: bool = False) -> bool:
        """Whether this ref may ever be force-updated by reconciliation."""
        return Reconcile.deletable(branch, cfg, fork=fork)

    @staticmethod
    def automation_owned(branch: str, cfg: GhConfig) -> bool:
        return any(branch.startswith(prefix) for prefix in cfg.realign.automation_prefixes)

    @staticmethod
    def decide(facts: BranchFacts, cfg: GhConfig) -> Decision:
        """Classify one open pull request without touching GitHub or Git."""
        policy = cfg.realign

        def result(
            action: str, reason: str, delete_branch: bool = False, notify: bool = False
        ) -> Decision:
            return Decision(
                facts.number, facts.branch, action, reason, delete_branch, notify, facts.fork
            )

        if not policy.reconcile_branches:
            return result(Reconcile.LEAVE, "branch reconciliation is disabled")
        if facts.fork:
            # A fork may be brought FORWARD but never rewritten. `update-branch` is the same
            # merge a maintainer performs by hand with GitHub's button, and it only succeeds
            # when the contributor left "allow maintainer edits" on — their consent, not ours.
            # Rebasing, closing, and deleting stay unreachable for a fork under every setting.
            if (
                facts.behind
                and cfg.branch_sync.enabled
                and cfg.branch_sync.update_contributor_branches
            ):
                return result(
                    Reconcile.UPDATE, "merging the integration branch forward into the fork"
                )
            return result(Reconcile.LEAVE, "a fork branch is never rewritten by this repository")
        if facts.branch in Reconcile.permanent_branches(cfg) or Reconcile._unsafe(facts.branch):
            return result(Reconcile.LEAVE, "permanent and unsafe refs are never reconciled")
        if facts.unique_commits == 0:
            if not policy.close_duplicates:
                return result(Reconcile.LEAVE, "closing duplicate pull requests is disabled")
            return result(
                Reconcile.CLOSE,
                "every commit is already upstream by patch identity, so nothing would be merged",
                delete_branch=policy.delete_duplicate_branches
                and Reconcile.deletable(facts.branch, cfg, fork=facts.fork),
            )
        if not Reconcile.automation_owned(facts.branch, cfg):
            # Someone else's history is not this automation's to rearrange, so a contributor
            # branch is brought forward by merge — the same operation as GitHub's own "Update
            # branch" button — and only when it is actually behind.
            if (
                facts.behind
                and cfg.branch_sync.enabled
                and cfg.branch_sync.update_contributor_branches
            ):
                return result(
                    Reconcile.UPDATE, "merging the integration branch forward into the branch"
                )
            return result(
                Reconcile.LEAVE,
                "a contributor's branch with unique work is left for its author",
                notify=policy.notify_contributor_branches and facts.behind,
            )
        if not facts.behind:
            return result(Reconcile.LEAVE, "already current with the integration branch")
        return result(
            Reconcile.REBASE, f"{facts.unique_commits} unique commit(s) replayed onto the new tip"
        )

    @staticmethod
    def _git_at(
        root: Path, *args: str, git: SubprocessGitRunnerInterface | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Git in a named directory. `merge_forward` does its work in a throwaway
        worktree, and `cwd` rather than `-C` keeps the subcommand in argv[1] where
        every caller -- and every test that drives this by intercepting the command --
        already looks for it."""
        return (git or SubprocessGitRunner()).run(args, cwd=root)

    @staticmethod
    def _git(
        cfg: GhConfig, *args: str, git: SubprocessGitRunnerInterface | None = None
    ) -> subprocess.CompletedProcess[str]:
        return Reconcile._git_at(cfg.root, *args, git=git)

    @staticmethod
    def unique_commits(
        cfg: GhConfig, branch: str, *, git: SubprocessGitRunnerInterface | None = None
    ) -> int:
        """Commits on `branch` whose patch is not already on the integration branch.

        `git cherry` compares by patch id, so a commit that the rewrite re-created upstream
        under a new SHA is correctly recognised as already present.
        """
        run = Reconcile._git(
            cfg, "cherry", f"origin/{cfg.integration_branch}", f"origin/{branch}", git=git
        )
        if run.returncode:
            # An unreadable ref is not a licence to guess; report work so it is left alone.
            return 1
        return sum(1 for line in run.stdout.splitlines() if line.startswith("+"))

    @staticmethod
    def is_behind(
        cfg: GhConfig, branch: str, *, git: SubprocessGitRunnerInterface | None = None
    ) -> bool:
        """Whether the integration tip is missing from this branch."""
        run = Reconcile._git(
            cfg,
            "merge-base",
            "--is-ancestor",
            f"origin/{cfg.integration_branch}",
            f"origin/{branch}",
            git=git,
        )
        return run.returncode != 0

    @staticmethod
    def merge_forward(
        cfg: GhConfig, branch: str, *, git: SubprocessGitRunnerInterface | None = None
    ) -> tuple[bool, str]:
        """Merge the integration branch into `branch` locally and publish the result.

        GitHub's update-branch endpoint refuses a branch it considers conflicting — which is
        precisely when the branch needs it. Its merge also runs without this repository's
        `.gitattributes`, so a changelog every branch appends to conflicts there while merging
        cleanly here. Doing the merge locally uses the declared drivers, and the result is an
        ordinary commit pushed without force: the branch is moved forward, never rewritten.
        """
        if not Reconcile.rebasable(branch, cfg):
            raise ValueError(f"refusing to merge into protected or unsafe branch {branch!r}")
        Reconcile._git(cfg, "fetch", "--quiet", "origin", cfg.integration_branch, branch, git=git)
        before = Reconcile._git(cfg, "rev-parse", f"origin/{branch}", git=git).stdout.strip()
        if not before:
            return False, "branch no longer exists"
        # A THROWAWAY WORKTREE, never the operator's own checkout. This runs unattended from
        # the merge train, and `checkout --detach` in the working tree somebody is using moves
        # them off their branch without asking. Worse, it half-succeeds: a checkout that fails
        # partway -- one unwritable path is enough -- leaves files from the other commit in
        # the tree with no merge in progress to abort, and the operator cannot tell that
        # wreckage from their own edits. A worktree cannot do either. It also means the merge
        # no longer needs a clean tree, which is what made running the train by hand a choice
        # between finishing the merge and keeping your work in progress.
        work = Path(tempfile.mkdtemp(prefix="vibey-gh-merge-forward-"))
        try:
            if Reconcile._git(
                cfg, "worktree", "add", "--quiet", "--detach", str(work), before, git=git
            ).returncode:
                return False, "could not check the branch out"
            Reconcile._git_at(work, "config", "user.name", "vibey[bot]", git=git)
            Reconcile._git_at(work, "config", "user.email", "adam@matthewsteinberger.com", git=git)
            # The whole point of merging here rather than letting GitHub do it: this tree
            # carries the repository's own `.gitattributes`, so a path declared `merge=union`
            # -- the changelog every branch appends to -- resolves instead of conflicting.
            merge = Reconcile._git_at(
                work,
                "merge",
                "--no-edit",
                "-m",
                f"chore: merge {cfg.integration_branch} into {branch}",
                f"origin/{cfg.integration_branch}",
                git=git,
            )
            if merge.returncode:
                Reconcile._git_at(work, "merge", "--abort", git=git)
                return False, "merge conflicted; left for ordinary conflict resolution"
            after = Reconcile._git_at(work, "rev-parse", "HEAD", git=git).stdout.strip()
            if after == before:
                return False, "already current"
            push = Reconcile._git_at(work, "push", "origin", f"HEAD:refs/heads/{branch}", git=git)
            if push.returncode:
                return False, f"push refused: {push.stderr.strip()}"
            return True, f"merged {cfg.integration_branch} forward as {after[:7]}"
        finally:
            # Always, including on the early returns above. A worktree left behind keeps its
            # administrative entry in the repository, and the next run refuses to add one at
            # a path Git still believes is registered.
            Reconcile._git(cfg, "worktree", "remove", "--force", str(work), git=git)
            shutil.rmtree(work, ignore_errors=True)

    @staticmethod
    def update_branch(
        cfg: GhConfig, number: int, *, forge: ForgeAdapterInterface | None = None
    ) -> tuple[bool, str]:
        """Merge the base forward using the forge's own update-branch operation.

        This is the "Update branch" button. It merges rather than rewrites and needs no local
        checkout, which is what makes it safe for a branch this automation does not own.
        Forks stay excluded anyway: `decide` refuses them before reaching here.
        """
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            return False, problem
        bound = forge.for_repository(name)
        ok, problem = bound.update_change_request_branch(number)
        if ok:
            return True, "the forge merged the base forward"
        return False, problem

    @staticmethod
    def open_pull_requests(
        cfg: GhConfig, *, forge: ForgeAdapterInterface | None = None
    ) -> list[BranchFacts]:
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(problem)
        bound = forge.for_repository(name)
        requests, problem = bound.open_change_request_branches(limit=100)
        if problem:
            raise RuntimeError(problem)
        facts = []
        for request in requests:
            branch = request.head_ref
            fork = request.cross_repository
            facts.append(
                BranchFacts(
                    number=request.number,
                    branch=branch,
                    fork=fork,
                    unique_commits=0 if not fork and not Reconcile._unsafe(branch) else 1,
                )
            )
        return facts

    @staticmethod
    def measure(
        cfg: GhConfig, facts: BranchFacts, *, git: SubprocessGitRunnerInterface | None = None
    ) -> BranchFacts:
        """Fill in the patch-identity count for a branch worth measuring.

        A fork's ref is not in this repository, so neither Git question can be asked of it.
        GitHub answers the only one that matters for a fork — whether it is behind — through
        the update-branch endpoint itself, which is a no-op when it is already current.
        """
        if facts.fork:
            return BranchFacts(facts.number, facts.branch, fork=True, unique_commits=1, behind=True)
        if Reconcile._unsafe(facts.branch) or facts.branch in Reconcile.permanent_branches(cfg):
            return facts
        return BranchFacts(
            number=facts.number,
            branch=facts.branch,
            fork=facts.fork,
            unique_commits=Reconcile.unique_commits(cfg, facts.branch, git=git),
            behind=Reconcile.is_behind(cfg, facts.branch, git=git),
        )

    @staticmethod
    def rebase_branch(
        cfg: GhConfig, branch: str, *, git: SubprocessGitRunnerInterface | None = None
    ) -> tuple[bool, str]:
        """Replay a branch onto the current integration tip, dropping duplicated commits."""
        if not Reconcile.rebasable(branch, cfg):
            raise ValueError(f"refusing to rebase protected or unsafe branch {branch!r}")
        Reconcile._git(cfg, "fetch", "--quiet", "origin", cfg.integration_branch, branch, git=git)
        before = Reconcile._git(cfg, "rev-parse", f"origin/{branch}", git=git).stdout.strip()
        if not before:
            return False, "branch no longer exists"
        if Reconcile._git(cfg, "checkout", "--quiet", "--detach", before, git=git).returncode:
            return False, "could not check the branch out"
        if Reconcile._git(cfg, "rebase", f"origin/{cfg.integration_branch}", git=git).returncode:
            Reconcile._git(cfg, "rebase", "--abort", git=git)
            return False, "rebase conflicted; left for ordinary conflict resolution"
        after = Reconcile._git(cfg, "rev-parse", "HEAD", git=git).stdout.strip()
        if after == before:
            return False, "already on the current tip"
        push = Reconcile._git(
            cfg,
            "push",
            f"--force-with-lease=refs/heads/{branch}:{before}",
            "origin",
            f"HEAD:refs/heads/{branch}",
            git=git,
        )
        if push.returncode:
            return False, f"push refused: {push.stderr.strip()}"
        return True, f"rebased {before[:7]} onto the new tip as {after[:7]}"

    @staticmethod
    def close_pull_request(
        cfg: GhConfig, decision: Decision, *, forge: ForgeAdapterInterface | None = None
    ) -> None:
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(problem)
        bound = forge.for_repository(name)
        body = (
            "Closing automatically: every commit on this branch is already on "
            f"`{cfg.integration_branch}` by patch identity.\n\n"
            "The integration branch was realigned onto the release branch, which replaces "
            "commits with rewritten copies carrying new SHAs. This branch still held the old "
            "copies, so Git reported a conflict for work that had in fact already landed. "
            "Nothing here would be merged, and nothing is lost by closing it."
        )
        bound.comment_on_change_request(decision.number, body)
        bound.close_change_request(decision.number)

    @staticmethod
    def notify(
        cfg: GhConfig, decision: Decision, *, forge: ForgeAdapterInterface | None = None
    ) -> None:
        """Tell a contributor why their branch suddenly conflicts, without touching it."""
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(problem)
        bound = forge.for_repository(name)
        text = (
            f"`{cfg.integration_branch}` was realigned onto `{cfg.release_branch}`, "
            "which replaced its commits with rewritten copies. If this branch now "
            "reports a conflict covering changes it did not make, rebase it onto the "
            "new tip:\n\n```bash\ngit fetch origin\n"
            f"git rebase origin/{cfg.integration_branch}\n```\n\n"
            "Automation left the branch untouched because it carries your own work."
        )
        bound.comment_on_change_request(decision.number, text)

    @staticmethod
    def delete_branch(
        cfg: GhConfig,
        branch: str,
        *,
        fork: bool = False,
        forge: ForgeAdapterInterface | None = None,
    ) -> bool:
        """Delete one topic branch. Refuses every permanent, fork, or unsafe ref by name."""
        if not Reconcile.deletable(branch, cfg, fork=fork):
            raise ValueError(f"refusing to delete protected or unsafe branch {branch!r}")
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(problem)
        bound = forge.for_repository(name)
        ok, _ = bound.delete_branch(branch)
        return ok

    @staticmethod
    def reconcile(
        cfg: GhConfig,
        *,
        dry_run: bool = False,
        forge: ForgeAdapterInterface | None = None,
        git: SubprocessGitRunnerInterface | None = None,
    ) -> list[dict[str, Any]]:
        """Decide and, unless `dry_run`, apply an action for every open pull request."""
        outcomes: list[dict[str, Any]] = []
        if not cfg.realign.reconcile_branches:
            return outcomes
        forge = ForgeSelector().resolve(forge, cfg)
        for raw in Reconcile.open_pull_requests(cfg, forge=forge):
            decision = Reconcile.decide(Reconcile.measure(cfg, raw, git=git), cfg)
            outcome: dict[str, Any] = {
                "pr": decision.number,
                "branch": decision.branch,
                "action": decision.action,
                "reason": decision.reason,
                "delete_branch": decision.delete_branch,
            }
            if not dry_run:
                if decision.action == Reconcile.REBASE:
                    changed, detail = Reconcile.rebase_branch(cfg, decision.branch, git=git)
                    outcome["applied"] = changed
                    outcome["detail"] = detail
                elif decision.action == Reconcile.CLOSE:
                    Reconcile.close_pull_request(cfg, decision, forge=forge)
                    outcome["applied"] = True
                    if decision.delete_branch:
                        outcome["deleted"] = Reconcile.delete_branch(
                            cfg, decision.branch, forge=forge
                        )
                elif decision.action == Reconcile.UPDATE:
                    applied, detail = Reconcile.update_branch(cfg, decision.number, forge=forge)
                    if not applied and not decision.fork:
                        # The forge refuses a branch it calls conflicting (or cannot update one
                        # server-side at all), and decides that without this repository's merge
                        # drivers. The same merge often succeeds here, so try it rather than
                        # leaving the branch stuck.
                        applied, detail = Reconcile.merge_forward(cfg, decision.branch, git=git)
                    outcome["applied"] = applied
                    outcome["detail"] = detail
                elif decision.notify:
                    Reconcile.notify(cfg, decision, forge=forge)
                    outcome["notified"] = True
            outcomes.append(outcome)
        return outcomes
