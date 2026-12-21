# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.commit_observation import CommitObservation
from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation
from vibey.infrastructure.gh.services.delivery_source_snapshot import DeliverySourceSnapshot
from vibey.infrastructure.gh.services.delivery_sources import DeliverySources
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.delivery_source_reader_interface import (
    DeliverySourceReaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface

type GitRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


class DeliverySourceReader(DeliverySourceReaderInterface):
    """Reads GitHub issue/PR state and the local complete git history."""

    def __init__(
        self,
        *,
        transport: GhTransportInterface | None = None,
        git_run: GitRunner | None = None,
    ) -> None:
        self._transport = transport or GhTransport()
        self._git_run = git_run or DeliverySources._run_git

    def read(self, repository: str, *, root: Path, limit: int = 1000) -> DeliverySourceSnapshot:
        if limit < 1:
            raise ValueError("delivery history limit must be positive")
        problems: list[str] = []
        issue_rows, issue_problem = self._transport.survey(
            [
                "issue",
                "list",
                "--repo",
                repository,
                "--state",
                "all",
                "--limit",
                str(limit),
                "--json",
                DeliverySources._ISSUE_FIELDS,
            ],
            cwd=root,
        )
        if issue_problem:
            problems.append(f"issues: {issue_problem}")
        pr_rows, pr_problem = self._transport.survey(
            [
                "pr",
                "list",
                "--repo",
                repository,
                "--state",
                "all",
                "--limit",
                str(limit),
                "--json",
                DeliverySources._PR_FIELDS,
            ],
            cwd=root,
        )
        if pr_problem:
            problems.append(f"pull requests: {pr_problem}")
        commit_rows, revision, git_problems = self._git_history(root)
        problems.extend(git_problems)
        return DeliverySourceSnapshot(
            issues=self._issues(issue_rows),
            pull_requests=self._pull_requests(pr_rows),
            commits=commit_rows,
            source_revision=revision,
            problems=tuple(problems),
        )

    @staticmethod
    def _issues(value: list[Any] | dict[str, Any]) -> tuple[IssueObservation, ...]:
        if not isinstance(value, list):
            return ()
        return tuple(
            IssueObservation(
                number=number,
                state=str(row.get("state", "")),
                is_pull_request=isinstance(row.get("pullRequest"), Mapping),
                labels=DeliverySources._labels(row.get("labels")),
            )
            for row in value
            if isinstance(row, Mapping)
            and (number := DeliverySources._integer(row.get("number"))) is not None
        )

    @staticmethod
    def _pull_requests(value: list[Any] | dict[str, Any]) -> tuple[PullRequestObservation, ...]:
        if not isinstance(value, list):
            return ()
        return tuple(
            PullRequestObservation(
                number=number,
                state=str(row.get("state", "")),
                merged_at=DeliverySources._optional_text(row.get("mergedAt")),
                labels=DeliverySources._labels(row.get("labels")),
            )
            for row in value
            if isinstance(row, Mapping)
            and (number := DeliverySources._integer(row.get("number"))) is not None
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
