# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The clean repo (sub-doctrine 9.a): technical clutter is drag; human messiness stays.

Surveys every way a repository — local clone and cloud forge alike — technically
accumulates machine-state mess, and cleans exactly the classes whose removal is
provably lossless. The doctrine's two halves are both load-bearing:

- **technically clean at all times, no exceptions**: merged-and-undeleted branches,
  closed-pull-request heads, gone-upstream locals, prunable worktrees, draft
  releases, and orphan tags do not accumulate;
- **human messiness is expressly welcome**: prose, discussions, imperfect words,
  work in progress — nothing here reads, judges, or touches the humans' material.

Losslessness governs `apply`, with two proofs because two merge styles exist:

- **ancestry** — a tip contained in a kept branch is preserved in history verbatim
  (merge-commit flows);
- **the forge's own deletion event** — squash and rebase merges rewrite SHAs, so a
  merged branch's tip is *never* an ancestor of anything kept; there, a local whose
  upstream is `[gone]` was deleted by the forge at merge time, and that event is the
  proof its content landed. `trust_forge_deletions` (default true) admits this
  proof; set it false in flows where remote branches die for other reasons.

Everything else (drafts, orphan tags, stashes, untracked files) is *reported* for
the human, never removed by a machine. Cleanup that could lose work is not cleanup;
it is the mess, wearing a uniform.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.tidy_report_interface import TidyReportInterface
from vibey.infrastructure.gh.services.not_supported import NotSupported


@dataclass(frozen=True)
class TidyReport(TidyReportInterface):
    # Provably-lossless deletions `apply` will perform:
    remote_merged: tuple[str, ...] = ()  # remote branches whose tips are in a kept branch
    local_merged: tuple[str, ...] = ()  # same, for the clone
    local_gone: tuple[str, ...] = ()  # locals whose upstream no longer exists
    prunable_worktrees: tuple[str, ...] = ()
    # Reported to the human, never machine-removed:
    draft_releases: tuple[str, ...] = ()
    orphan_tags: tuple[str, ...] = ()  # tags on commits no kept branch contains
    stashes: int = 0
    untracked: int = 0
    problems: tuple[str, ...] = field(default=())

    @property
    def deletable(self) -> int:
        return (
            len(self.remote_merged)
            + len(self.local_merged)
            + len(self.local_gone)
            + len(self.prunable_worktrees)
        )

    @property
    def clean(self) -> bool:
        """Cloud-and-clone technical cleanliness, the doctrine's bar."""
        return self.deletable == 0 and not self.draft_releases and not self.orphan_tags

    @staticmethod
    def _git(root: Path, *args: str) -> str:
        run = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
        return run.stdout if run.returncode == 0 else ""

    @staticmethod
    def _kept(cfg: GhConfig) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys((cfg.integration_branch, cfg.release_branch, *cfg.tidy.keep_branches))
        )

    @staticmethod
    def _contained(root: Path, tip: str, kept_remote: list[str]) -> bool:
        for keeper in kept_remote:
            run = subprocess.run(
                ["git", "merge-base", "--is-ancestor", tip, keeper],
                cwd=root,
                capture_output=True,
                check=False,
            )
            if run.returncode == 0:
                return True
        return False

    @staticmethod
    def survey(
        cfg: GhConfig,
        local: bool = True,
        refresh: bool = True,
        *,
        forge: ForgeAdapterInterface | None = None,
    ) -> TidyReport:
        """Enumerate the mess. `local=False` (CI) surveys only the cloud classes —
        an ephemeral runner's clone has no stashes or worktrees worth judging.

        `refresh` fetches and prunes the remote-tracking refs first, so a survey that
        precedes a deletion judges what origin holds now rather than what this clone last
        saw. It is a parameter and deliberately not a configuration key: a read-only
        caller passes False because it must not write to the clone at all, and that is a
        property of the caller, not a preference an adopter should be able to invert into
        a mutating `check`. A survey that did not refresh can only be wrong about refs
        that moved upstream since the last fetch, which is a report, never a deletion.

        Every class the survey could not look at becomes a `problems` entry and is left
        out of the verdict, because finding nothing because you could not ask is not the
        same as finding nothing. That is the forge adapter's own contract: each of its
        answers comes with a problem that is empty exactly when the forge answered.

        `forge` is the repository's forge, chosen from `[platform]` when not given. The
        survey asks it two forge-neutral questions and never names a platform itself."""
        root = cfg.root
        kept = TidyReport._kept(cfg)
        problems: list[str] = []
        if refresh:
            TidyReport._git(root, "fetch", "--prune", "--quiet", "origin")
        kept_remote = [
            f"origin/{b}" for b in kept if TidyReport._git(root, "rev-parse", f"origin/{b}")
        ]
        if not kept_remote:
            return TidyReport(problems=("no kept branch resolves on origin; refusing to judge",))
        if forge is None:
            forge = ForgeSelector().select(cfg)
        pr_heads, forge_problem = forge.open_change_request_heads(limit=200)
        judged = not forge_problem
        if forge_problem:
            problems.append(f"{forge_problem}; merged branches were not judged")

        # A merged-branch verdict needs the open pull requests to keep live heads out of
        # it. Without them the class is not judged at all: naming a branch someone is
        # working on as clutter is worse than saying nothing about the class.
        remote_merged: list[str] = []
        if judged:
            for line in TidyReport._git(
                root, "branch", "-r", "--format=%(refname:short)"
            ).splitlines():
                name = line.strip()
                short = name.removeprefix("origin/")
                if not name.startswith("origin/") or "HEAD" in short:
                    continue
                if short in kept or short in pr_heads:
                    continue
                tip = TidyReport._git(root, "rev-parse", name).strip()
                if tip and TidyReport._contained(root, tip, kept_remote):
                    remote_merged.append(short)

        releases, release_problem = forge.releases(limit=100)
        # A forge with no release object (Bitbucket's `NotSupported`) has no draft release to
        # leave behind: that is an answer, not a failure to look, so it is not a problem.
        if release_problem and not NotSupported.is_problem(release_problem):
            problems.append(f"{release_problem}; draft releases were not judged")
        drafts = [release.label for release in releases if release.draft]

        orphan_tags: list[str] = []
        for tag in TidyReport._git(root, "tag", "--list").splitlines():
            tag = tag.strip()
            if not tag:
                continue
            tip = TidyReport._git(root, "rev-parse", f"{tag}^{{commit}}").strip()
            if tip and not TidyReport._contained(root, tip, kept_remote):
                orphan_tags.append(tag)

        local_merged: list[str] = []
        local_gone: list[str] = []
        prunable: list[str] = []
        stashes = 0
        untracked = 0
        if local:
            current = TidyReport._git(root, "branch", "--show-current").strip()
            fmt = "%(refname:short)\t%(upstream:track)"
            for line in TidyReport._git(root, "branch", "--format=" + fmt).splitlines():
                name, _, track = line.partition("\t")
                name = name.strip()
                if not name or name == current or name in kept:
                    continue
                if "[gone]" in track:
                    local_gone.append(name)
                    continue
                if not judged or name in pr_heads:
                    continue
                tip = TidyReport._git(root, "rev-parse", name).strip()
                if tip and TidyReport._contained(root, tip, kept_remote):
                    local_merged.append(name)
            main = str(Path(root).resolve())
            for block in (
                TidyReport._git(root, "worktree", "list", "--porcelain").strip().split("\n\n")
            ):
                lines = block.splitlines()
                path = next(
                    (
                        ln.removeprefix("worktree ").strip()
                        for ln in lines
                        if ln.startswith("worktree ")
                    ),
                    "",
                )
                if not path or path == main:
                    continue
                if any(ln.startswith("prunable") for ln in lines):
                    prunable.append(path)
            stashes = len(TidyReport._git(root, "stash", "list").splitlines())
            untracked = len(
                TidyReport._git(
                    root, "status", "--porcelain", "--untracked-files=normal"
                ).splitlines()
            )

        return TidyReport(
            remote_merged=tuple(remote_merged),
            local_merged=tuple(local_merged),
            local_gone=tuple(local_gone),
            prunable_worktrees=tuple(prunable),
            draft_releases=tuple(drafts),
            orphan_tags=tuple(orphan_tags),
            stashes=stashes,
            untracked=untracked,
            problems=tuple(problems),
        )

    @staticmethod
    def apply(
        cfg: GhConfig,
        report: TidyReport,
        run: Callable[..., subprocess.CompletedProcess[bytes]] = subprocess.run,
    ) -> tuple[str, ...]:
        """Delete exactly the provably-lossless classes; return what was done."""
        root = cfg.root
        actions: list[str] = []
        for short in report.remote_merged:
            result = run(
                ["git", "push", "--quiet", "origin", "--delete", short],
                cwd=root,
                capture_output=True,
                check=False,
            )
            actions.append(
                f"deleted origin/{short}"
                if result.returncode == 0
                else f"could not delete origin/{short}"
            )
        gone = report.local_gone if cfg.tidy.trust_forge_deletions else ()
        for name in (*report.local_merged, *gone):
            result = run(
                ["git", "branch", "--quiet", "-D", name],
                cwd=root,
                capture_output=True,
                check=False,
            )
            actions.append(
                f"deleted local {name}" if result.returncode == 0 else f"could not delete {name}"
            )
        if report.prunable_worktrees:
            run(["git", "worktree", "prune"], cwd=root, capture_output=True, check=False)
            actions.append(f"pruned {len(report.prunable_worktrees)} worktree(s)")
        return tuple(actions)
