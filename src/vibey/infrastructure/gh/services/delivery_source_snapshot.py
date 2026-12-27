# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from vibey.infrastructure.gh.models.commit_observation import CommitObservation
from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation
from vibey.infrastructure.gh.services.interfaces.delivery_source_snapshot_interface import (
    DeliverySourceSnapshotInterface,
)


@dataclass(frozen=True, slots=True)
class DeliverySourceSnapshot(DeliverySourceSnapshotInterface):
    issues: tuple[IssueObservation, ...] = ()
    pull_requests: tuple[PullRequestObservation, ...] = ()
    commits: tuple[CommitObservation, ...] = ()
    source_revision: str = "unknown"
    problems: tuple[str, ...] = ()

    @property
    def fingerprint(self) -> str:
        document = {
            "revision": self.source_revision,
            "issues": [self._issue(i) for i in self.issues],
            "pull_requests": [self._pr(p) for p in self.pull_requests],
            "commits": [self._commit(c) for c in self.commits],
        }
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _issue(issue: IssueObservation) -> dict[str, object]:
        return {
            "number": issue.number,
            "state": issue.state,
            "is_pull_request": issue.is_pull_request,
            "labels": issue.labels,
        }

    @staticmethod
    def _pr(pull: PullRequestObservation) -> dict[str, object]:
        return {
            "number": pull.number,
            "state": pull.state,
            "merged_at": pull.merged_at,
            "labels": pull.labels,
        }

    @staticmethod
    def _commit(commit: CommitObservation) -> dict[str, object]:
        return {"sha": commit.sha, "committed_at": commit.committed_at}
