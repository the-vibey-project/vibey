# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""GitLab REST objects, translated into the facts the merge train and PR automation read.

Those decision functions read a mapping keyed by the historical `gh pr view --json` field
names (`vibey.infrastructure.gh.models.forge.Forge.CHANGE_REQUEST_FACT_KEYS`). This class produces that mapping from a
GitLab merge request, its commit statuses and its approvals. Pure: no I/O, no clock, no
state. Every read uses `.get` with a default, so a missing field is the empty value of its
type and never an exception.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.services.interfaces.git_lab_facts_interface import GitLabFactsInterface


class GitLabFacts(GitLabFactsInterface):
    """Translates GitLab merge requests and their statuses, approvals and notes."""

    _STATES = {"opened": "OPEN", "merged": "MERGED"}

    _ROLLUP_CONCLUSIONS = {
        "success": "SUCCESS",
        "failed": "FAILURE",
        "canceled": "CANCELLED",
        "skipped": "SKIPPED",
    }

    _RESULT_CONCLUSIONS = {
        "success": "success",
        "failed": "failure",
        "canceled": "cancelled",
        "skipped": "skipped",
    }

    def state(self, mr: Mapping[str, Any]) -> str:
        return GitLabFacts._STATES.get(str(mr.get("state")), "CLOSED")

    def draft(self, mr: Mapping[str, Any]) -> bool:
        return bool(mr.get("draft") or mr.get("work_in_progress"))

    def rollup_entry(self, status: Mapping[str, Any]) -> dict[str, Any]:
        conclusion = GitLabFacts._ROLLUP_CONCLUSIONS.get(str(status.get("status")))
        return {
            "name": str(status.get("name") or ""),
            "status": "COMPLETED" if conclusion else "IN_PROGRESS",
            "conclusion": conclusion,
            "startedAt": str(status.get("started_at") or status.get("created_at") or ""),
            "completedAt": str(status.get("finished_at") or ""),
            "detailsUrl": str(status.get("target_url") or ""),
        }

    def check_result(self, status: Mapping[str, Any], sha: str) -> CheckResult:
        conclusion = GitLabFacts._RESULT_CONCLUSIONS.get(str(status.get("status")), "")
        return CheckResult(str(status.get("name") or ""), sha, conclusion)

    def review_decision(self, approvals: Mapping[str, Any]) -> str:
        # GitLab answers `approved: true` when no approval is required at all, so a named
        # approver must stand behind it: no approver never reads as a human's approval.
        approved = approvals.get("approved") and bool(approvals.get("approved_by"))
        return "APPROVED" if approved else ""

    def issue(self, raw: dict[str, Any], notes: list[dict[str, Any]]) -> dict[str, Any]:
        author = raw.get("author") or {}
        return {
            "number": int(raw["iid"]),
            "title": str(raw.get("title") or ""),
            "body": str(raw.get("description") or ""),
            "state": "OPEN" if raw.get("state") == "opened" else "CLOSED",
            "author": {"login": str(author.get("username") or "")},
            "labels": [{"name": str(label)} for label in raw.get("labels") or []],
            "comments": [self.comment(note) for note in notes if not note.get("system")],
            "createdAt": str(raw.get("created_at") or ""),
            "url": str(raw.get("web_url") or ""),
        }

    def comment(self, note: Mapping[str, Any]) -> dict[str, Any]:
        author = note.get("author") or {}
        return {
            "id": str(note.get("id") or ""),
            "url": "",  # GitLab notes carry no web URL
            "body": str(note.get("body") or ""),
            "author": {"login": str(author.get("username") or "")},
            "createdAt": str(note.get("created_at") or ""),
            "noteable_type": str(note.get("noteable_type") or ""),
            "noteable_iid": note.get("noteable_iid"),
        }

    def change_request(
        self,
        mr: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        approvals: Mapping[str, Any],
    ) -> dict[str, Any]:
        author = mr.get("author") or {}
        merge_status = mr.get("detailed_merge_status")
        behind = merge_status == "need_rebase"
        # A reviewer's requested changes block the merge on GitLab and outrank an approval.
        decision = self.review_decision(approvals)
        if merge_status == "requested_changes":
            decision = "CHANGES_REQUESTED"
        facts: dict[str, Any] = {
            "number": int(mr.get("iid") or 0),
            "title": str(mr.get("title") or ""),
            "body": str(mr.get("description") or ""),
            "state": self.state(mr),
            "isDraft": self.draft(mr),
            "mergeable": "CONFLICTING" if mr.get("has_conflicts") else "MERGEABLE",
            "mergeStateStatus": "BEHIND" if behind else "UNKNOWN",
            "reviewDecision": decision,
            "statusCheckRollup": [self.rollup_entry(status) for status in statuses],
            "author": {"login": str(author.get("username") or "")},
            "labels": [{"name": str(label)} for label in mr.get("labels") or []],
            "headRefOid": str(mr.get("sha") or ""),
            "headRefName": str(mr.get("source_branch") or ""),
            "baseRefName": str(mr.get("target_branch") or ""),
            "isCrossRepository": mr.get("source_project_id") != mr.get("target_project_id"),
        }
        count = mr.get("changes_count")
        if isinstance(count, str) and count.isdigit():  # GitLab may send "1000+"
            facts["changedFiles"] = int(count)
        return facts

    def threaded(
        self,
        mr: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        approvals: Mapping[str, Any],
        notes: Sequence[Mapping[str, Any]],
        source_project: Mapping[str, Any],
    ) -> dict[str, Any]:
        facts = self.change_request(mr, statuses, approvals)
        facts.pop("changedFiles", None)
        facts["comments"] = [self.comment(note) for note in notes if note.get("system") is not True]
        facts["headRepository"] = {"name": str(source_project.get("path") or "")}
        namespace = source_project.get("namespace") or {}
        facts["headRepositoryOwner"] = {"login": str(namespace.get("full_path") or "")}
        return facts

    def branch_request(self, raw: dict[str, Any]) -> ChangeRequest:
        return ChangeRequest(
            number=int(raw["iid"]),
            head_ref=str(raw.get("source_branch") or ""),
            head_sha=str(raw.get("sha") or ""),
            base_ref=str(raw.get("target_branch") or ""),
            title=str(raw.get("title") or ""),
            body=str(raw.get("description") or ""),
            state="OPEN",
            cross_repository=bool(raw.get("source_project_id") != raw.get("target_project_id")),
        )

    def review_comment(self, note: dict[str, Any], pull_request_url: str) -> dict[str, Any]:
        author = note.get("author") or {}
        position = note.get("position") or {}
        return {
            "id": note.get("id"),
            "body": str(note.get("body") or ""),
            "user": {"login": str(author.get("username") or "")},
            "path": str(position.get("new_path") or ""),
            "line": position.get("new_line"),
            "original_line": position.get("old_line"),
            "diff_hunk": "",
            "pull_request_url": pull_request_url,
        }

    def thread_page(
        self, numbers: tuple[int, ...], discussions: list[dict[str, Any]]
    ) -> dict[str, Any]:
        threads = []
        for discussion in discussions:
            notes = discussion.get("notes") or []
            resolvable = [note for note in notes if note.get("resolvable")]
            if not resolvable:
                continue
            first = notes[0]
            position = first.get("position") or {}
            author = first.get("author") or {}
            node = {
                "path": str(position.get("new_path") or position.get("old_path") or ""),
                "line": position.get("new_line"),
                "originalLine": position.get("old_line"),
                "body": str(first.get("body") or ""),
                "author": {"login": str(author.get("username") or "")},
            }
            resolved = all(note.get("resolved") for note in resolvable)
            threads.append({"isResolved": resolved, "comments": {"nodes": [node]}})
        return self._thread_envelope(numbers, threads)

    @staticmethod
    def _thread_envelope(numbers: tuple[int, ...], threads: list[dict[str, Any]]) -> dict[str, Any]:
        """GitHub's GraphQL envelope: one page, the first number holding every thread and a
        second number (a sibling on the same head) holding none."""
        nodes: list[dict[str, Any]] = []
        for index, number in enumerate(numbers[:2]):
            nodes.append(
                {
                    "number": number,
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": threads if index == 0 else [],
                    },
                }
            )
        return {"data": {"repository": {"pullRequests": {"nodes": nodes}}}}
