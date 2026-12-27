# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Forgejo REST objects, translated into the facts the merge train and PR automation read.

Those decision functions read a mapping keyed by the historical `gh pr view --json` field
names (`vibey.infrastructure.gh.models.forge.Forge.CHANGE_REQUEST_FACT_KEYS`). This class produces that mapping from a
Forgejo pull request, its commit statuses and its reviews, so the default forge reaches the
same decisions GitHub does. Pure: no I/O, no clock, no state. Every read uses `.get` with a
default, so a missing field is the empty value of its type and never an exception.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.services.interfaces.forgejo_facts_interface import (
    ForgejoFactsInterface,
)


class ForgejoFacts(ForgejoFactsInterface):
    """Translates Forgejo pull requests and their statuses, reviews and comments."""

    _EVENT_SUFFIX = re.compile(r" \([a-z_]+\)$")

    _ROLLUP_CONCLUSIONS = {
        "success": "SUCCESS",
        "failure": "FAILURE",
        "error": "FAILURE",
        "warning": "NEUTRAL",
    }

    _RESULT_CONCLUSIONS = {
        "success": "success",
        "failure": "failure",
        "error": "failure",
        "warning": "neutral",
    }

    def state(self, raw: Mapping[str, Any]) -> str:
        if raw.get("merged"):
            return "MERGED"
        return "OPEN" if raw.get("state") == "open" else "CLOSED"

    def draft(self, pull: Mapping[str, Any]) -> bool:
        flag = pull.get("draft")
        if isinstance(flag, bool):
            return flag
        title = str(pull.get("title") or "")
        return title.lstrip().lower().startswith(("wip:", "[wip]"))

    def check_name(self, context: str) -> str:
        return ForgejoFacts._EVENT_SUFFIX.sub("", context, count=1)

    def rollup_entry(self, status: Mapping[str, Any]) -> dict[str, Any]:
        # A commit status names its state `status`; only the combined answer says `state`.
        state = status.get("status")
        return {
            "name": self.check_name(str(status.get("context") or "")),
            "status": "IN_PROGRESS" if state == "pending" else "COMPLETED",
            "conclusion": ForgejoFacts._ROLLUP_CONCLUSIONS.get(str(state)),
            "startedAt": str(status.get("created_at") or ""),
            "completedAt": str(status.get("updated_at") or ""),
            "detailsUrl": str(status.get("target_url") or ""),
        }

    def check_result(self, status: Mapping[str, Any], sha: str) -> CheckResult:
        name = self.check_name(str(status.get("context") or ""))
        return CheckResult(
            name, sha, ForgejoFacts._RESULT_CONCLUSIONS.get(str(status.get("status")), "")
        )

    def review_decision(self, reviews: Sequence[Mapping[str, Any]]) -> str:
        latest: dict[str, str] = {}
        for review in reviews:
            state = review.get("state")
            if review.get("dismissed") is True or state not in {"APPROVED", "REQUEST_CHANGES"}:
                continue
            user = review.get("user") or {}
            latest[str(user.get("login") or "")] = str(state)
        if "REQUEST_CHANGES" in latest.values():
            return "CHANGES_REQUESTED"
        return "APPROVED" if "APPROVED" in latest.values() else ""

    def comment(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "id": str(raw.get("id") or ""),
            "url": str(raw.get("html_url") or ""),
            "body": str(raw.get("body") or ""),
            "author": {"login": self._login(raw.get("user"))},
            "createdAt": str(raw.get("created_at") or ""),
        }

    def issue(self, raw: dict[str, Any], comments: list[dict[str, Any]]) -> dict[str, Any]:
        facts = {
            "number": int(raw["number"]),
            "title": str(raw.get("title") or ""),
            "body": str(raw.get("body") or ""),
            "state": "OPEN" if raw.get("state") == "open" else "CLOSED",
            "author": {"login": self._login(raw.get("user"))},
            "labels": [
                {"name": str(label.get("name") or "")}
                for label in raw.get("labels") or []
                if isinstance(label, dict)
            ],
            "comments": [self.comment(item) for item in comments],
            "createdAt": str(raw.get("created_at") or ""),
            "url": str(raw.get("html_url") or ""),
        }
        if raw.get("pull_request") is not None:
            # issue automation skips anything that carries this key (a pull request).
            facts["pull_request"] = raw["pull_request"]
        return facts

    def subject(self, raw: dict[str, Any], comments: list[dict[str, Any]]) -> dict[str, Any]:
        issue = self.issue(raw, comments)
        facts = {key: issue[key] for key in Forge.SUBJECT_FACT_KEYS if key in issue}
        facts["isPullRequest"] = raw.get("pull_request") is not None
        return facts

    def change_request(
        self,
        pull: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        reviews: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        head = pull.get("head") or {}
        base = pull.get("base") or {}
        facts: dict[str, Any] = {
            "number": int(pull.get("number") or 0),
            "title": str(pull.get("title") or ""),
            "body": str(pull.get("body") or ""),
            "state": self.state(pull),
            "isDraft": self.draft(pull),
            "mergeable": self._mergeable(pull.get("mergeable")),
            "mergeStateStatus": "UNKNOWN",  # Forgejo cannot say a pull request is behind
            "reviewDecision": self.review_decision(reviews),
            "statusCheckRollup": [self.rollup_entry(status) for status in statuses],
            "author": {"login": self._login(pull.get("user"))},
            "labels": [
                {"name": str(label.get("name") or "")}
                for label in pull.get("labels") or []
                if isinstance(label, dict)
            ],
            "headRefOid": str(head.get("sha") or ""),
            "headRefName": str(head.get("ref") or ""),
            "baseRefName": str(base.get("ref") or ""),
            "isCrossRepository": self._cross_repository(head, base),
        }
        count = pull.get("changed_files")
        if isinstance(count, int) and not isinstance(count, bool):
            facts["changedFiles"] = count
        return facts

    def threaded(
        self,
        pull: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        reviews: Sequence[Mapping[str, Any]],
        comments: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        facts = self.change_request(pull, statuses, reviews)
        facts.pop("changedFiles", None)
        repo = (pull.get("head") or {}).get("repo") or {}
        facts["comments"] = [self.comment(comment) for comment in comments]
        facts["headRepository"] = {"name": str(repo.get("name") or "")}
        owner = repo.get("owner") or {}
        facts["headRepositoryOwner"] = {"login": str(owner.get("login") or "")}
        return facts

    @staticmethod
    def _login(user: Any) -> str:
        user = user or {}
        return str(user.get("login") or user.get("username") or "")

    def branch_request(self, raw: dict[str, Any]) -> ChangeRequest:
        head = raw.get("head") or {}
        base = raw.get("base") or {}
        return ChangeRequest(
            number=int(raw["number"]),
            head_ref=str(head.get("ref") or ""),
            head_sha=str(head.get("sha") or ""),
            base_ref=str(base.get("ref") or ""),
            title=str(raw.get("title") or ""),
            body=str(raw.get("body") or ""),
            state="OPEN",
            cross_repository=self._cross_repository(head, base),
        )

    @staticmethod
    def _mergeable(value: Any) -> str:
        if value is True:
            return "MERGEABLE"
        return "CONFLICTING" if value is False else "UNKNOWN"

    @staticmethod
    def _cross_repository(head: Mapping[str, Any], base: Mapping[str, Any]) -> bool:
        head_id, base_id = head.get("repo_id"), base.get("repo_id")
        if isinstance(head_id, int) and isinstance(base_id, int):
            return head_id != base_id
        return False

    def review_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        user = raw.get("user") or {}
        return {
            "id": raw.get("id"),
            "body": str(raw.get("body") or ""),
            "user": {"login": str(user.get("login") or user.get("username") or "")},
            "path": str(raw.get("path") or ""),
            "line": raw.get("position"),
            "original_line": raw.get("original_position"),
            "diff_hunk": str(raw.get("diff_hunk") or ""),
            "pull_request_url": str(raw.get("pull_request_url") or ""),
        }

    def thread_page(
        self, numbers: tuple[int, ...], comments: list[dict[str, Any]]
    ) -> dict[str, Any]:
        ordered = sorted(
            comments, key=lambda c: (str(c.get("created_at") or ""), int(c.get("id") or 0))
        )
        groups: dict[tuple[str, Any], list[dict[str, Any]]] = {}
        for comment in ordered:
            key = (
                str(comment.get("path") or ""),
                comment.get("position") or comment.get("original_position"),
            )
            groups.setdefault(key, []).append(comment)
        threads = []
        for group in groups.values():
            first = group[0]
            user = first.get("user") or {}
            node = {
                "path": str(first.get("path") or ""),
                "line": first.get("position"),
                "originalLine": first.get("original_position"),
                "body": str(first.get("body") or ""),
                "author": {"login": str(user.get("login") or user.get("username") or "")},
            }
            resolved = any(c.get("resolver") is not None for c in group)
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
