# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.commit_observation import CommitObservation
from vibey.infrastructure.gh.services.delivery_source_snapshot import DeliverySourceSnapshot
from vibey.infrastructure.gh.services.delivery_sources import DeliverySources
from vibey.infrastructure.gh.services.interfaces.delivery_source_reader_interface import (
    DeliverySourceReaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)

type GitRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


class DeliverySourceReader(DeliverySourceReaderInterface):
    """Reads issue and change-request state through the forge adapter, and the local git history."""

    def __init__(
        self,
        *,
        forge: ForgeAdapterInterface,
        git_run: GitRunner | None = None,
    ) -> None:
        self._forge = forge
        self._git_run = git_run or DeliverySources._run_git

    def read(self, repository: str, *, root: Path, limit: int = 1000) -> DeliverySourceSnapshot:
        if limit < 1:
            raise ValueError("delivery history limit must be positive")
        forge = self._forge.for_repository(repository)
        problems: list[str] = []
        issues, issue_problem = forge.delivery_issues(limit=limit)
        if issue_problem:
            problems.append(f"issues: {issue_problem}")
        pulls, pr_problem = forge.delivery_change_requests(limit=limit)
        if pr_problem:
            problems.append(f"pull requests: {pr_problem}")
        commit_rows, revision, git_problems = self._git_history(root)
        problems.extend(git_problems)
        return DeliverySourceSnapshot(
            issues=issues,
            pull_requests=pulls,
            commits=commit_rows,
            source_revision=revision,
            problems=tuple(problems),
        )

    def _git_history(
        self, root: Path
    ) -> tuple[tuple[CommitObservation, ...], str, tuple[str, ...]]:
        problems: list[str] = []
        # The integration checkout is the work history.  ``--all`` would count stale
        # feature refs and double-count commits that are reachable through more than one
        # local branch, making throughput depend on checkout clutter rather than delivery.
        log = self._git_run(("log", "--format=%H%x09%cI", "HEAD"), root)
        commits: list[CommitObservation] = []
        if log.returncode:
            problems.append(
                f"git history: {(log.stderr or log.stdout).strip() or 'git log failed'}"
            )
        else:
            for line in log.stdout.splitlines():
                sha, separator, committed_at = line.partition("\t")
                if separator and sha and committed_at:
                    commits.append(CommitObservation(sha=sha, committed_at=committed_at))
        revision_run = self._git_run(("rev-parse", "HEAD"), root)
        if revision_run.returncode:
            problems.append(
                f"git revision: {(revision_run.stderr or revision_run.stdout).strip() or 'git rev-parse failed'}"
            )
            revision = "unknown"
        else:
            revision = revision_run.stdout.strip() or "unknown"
        return tuple(commits), revision, tuple(problems)
