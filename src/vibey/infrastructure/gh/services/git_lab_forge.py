# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The GitLab forge adapter: the forge-neutral verbs, spoken as REST API calls.

Implements `vibey.infrastructure.gh.services.interfaces.forge_adapter_interface` on the `GitLabTransport`.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any
from urllib.parse import quote

from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.branch_access import BranchAccess
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.forge_comment import ForgeComment
from vibey.infrastructure.gh.models.forge_issue import ForgeIssue
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.forge_release import ForgeRelease
from vibey.infrastructure.gh.models.forge_review import ForgeReview
from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation
from vibey.infrastructure.gh.services.delivery_sources import DeliverySources
from vibey.infrastructure.gh.services.git_lab_facts import GitLabFacts
from vibey.infrastructure.gh.services.git_lab_transport import GitLabTransport
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.git_lab_forge_interface import GitLabForgeInterface
from vibey.infrastructure.gh.services.not_supported import NotSupported


@dataclass(frozen=True)
class GitLabForge(GitLabForgeInterface, ForgeAdapterInterface):
    """One GitLab repository, reached through `GitLabTransport`."""

    _DRAFT_PREFIX = re.compile(r"^\s*(?:Draft:|\[Draft\]|\(Draft\))\s*", re.IGNORECASE)

    root: WorkingDirectory
    repository: str = ""
    transport: ForgeTransportInterface = field(default_factory=GitLabTransport)
    page_size: int = 100
    max_pages: int = 100
    host: str = "gitlab.com"
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False, compare=False)

    def for_repository(self, repository: str) -> GitLabForge:
        return replace(self, repository=repository)

    def list_artifacts(
        self,
        forge_class: str,
        since: str | None = None,
        page: int = 1,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], str]:
        paths = {
            "issue": f"projects/{self._project()}/issues",
            "change-request": f"projects/{self._project()}/merge_requests",
            "release": f"projects/{self._project()}/releases",
            "label": f"projects/{self._project()}/labels",
        }
        path = paths.get(forge_class)
        if path is None:
            return [], f"GitLab adapter does not support artifact class {forge_class!r}"
        query = f"?page={page}&per_page={limit}"
        if since:
            query += f"&updated_after={since}"
        value, problem = self.transport.survey([path + query], cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(value, list):
            return [], "Expected list of artifacts"
        return [item for item in value if isinstance(item, dict)], ""

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        # GitLab: /projects/:id/merge_requests
        project = self._project()
        pulls, problem = self._pages(f"projects/{project}/merge_requests?state=opened", most=limit)
        heads = frozenset(
            head for pull in pulls if isinstance(head := pull.get("source_branch"), str)
        )
        return heads, problem

    def delivery_issues(self, *, limit: int) -> tuple[tuple[IssueObservation, ...], str]:
        rows, problem = self._pages(f"projects/{self._project()}/issues?scope=all", most=limit)
        return DeliverySources.issues([self._delivery_row(row) for row in rows]), problem

    def delivery_change_requests(
        self, *, limit: int
    ) -> tuple[tuple[PullRequestObservation, ...], str]:
        path = f"projects/{self._project()}/merge_requests?scope=all&state=all"
        rows, problem = self._pages(path, most=limit)
        return DeliverySources.pull_requests([self._delivery_row(row) for row in rows]), problem

    @staticmethod
    def _delivery_row(row: Mapping[str, Any]) -> dict[str, Any]:
        """One listed object in the shape the forecast reads: GitLab's states and its plain
        label names are translated, and its per-project `iid` is the number."""
        state = str(row.get("state", ""))
        labels = row.get("labels")
        return {
            "number": row.get("iid"),
            "state": {"opened": "OPEN", "merged": "MERGED"}.get(state, "CLOSED"),
            "mergedAt": row.get("merged_at"),
            "labels": [{"name": name} for name in labels] if isinstance(labels, list) else [],
        }

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        # GitLab: /projects/:id/releases
        rows, problem = self._pages(f"projects/{self._project()}/releases", most=limit)
        releases = tuple(
            ForgeRelease(
                tag=str(row.get("tag_name", "")),
                name=str(row.get("name", "")),
                draft=False,  # GitLab releases don't have a simple 'draft' flag like GH
            )
            for row in rows
        )
        return releases, problem

    def get_change_request(self, number: int) -> tuple[ChangeRequest | None, str]:
        val, problem = self.transport.survey(
            [f"projects/{self._project()}/merge_requests/{number}"], cwd=self.root
        )
        if problem:
            return None, problem
        if not isinstance(val, dict):
            return None, f"Expected object for MR {number}"
        return (
            ChangeRequest(
                number=int(val.get("iid", 0)),
                head_ref=str(val.get("source_branch", "")),
                head_sha=str(val.get("sha", "")),
                base_ref=str(val.get("target_branch", "")),
                title=str(val.get("title", "")),
                body=str(val.get("description", "")),
                state=str(val.get("state", "")),
            ),
            "",
        )

    def get_issue(self, number: int) -> tuple[ForgeIssue | None, str]:
        val, problem = self.transport.survey(
            [f"projects/{self._project()}/issues/{number}"], cwd=self.root
        )
        if problem:
            return None, problem
        if not isinstance(val, dict):
            return None, f"Expected object for issue {number}"
        return (
            ForgeIssue(
                number=int(val.get("iid", 0)),
                title=str(val.get("title", "")),
                body=str(val.get("description", "")),
                state=str(val.get("state", "")),
            ),
            "",
        )

    def get_issue_thread(self, number: int) -> tuple[tuple[ForgeComment, ...], str]:
        # Issues and MRs have separate comment endpoints in GitLab
        # We try issues first, then MRs
        val, problem = self.transport.survey(
            [f"projects/{self._project()}/issues/{number}/notes"], cwd=self.root
        )
        if problem:
            val, problem = self.transport.survey(
                [f"projects/{self._project()}/merge_requests/{number}/notes"], cwd=self.root
            )

        if problem:
            return (), problem
        if not isinstance(val, list):
            return (), "Comments field is not a list"
        return (
            tuple(
                ForgeComment(
                    id=str(c.get("id", "")),
                    author=str(c.get("author", {}).get("username", "")),
                    body=str(c.get("body", "")),
                )
                for c in val
                if isinstance(c, dict)
            ),
            "",
        )

    def get_reviews(self, number: int) -> tuple[tuple[ForgeReview, ...], str]:
        # GitLab reviews are "Approvals" or "Discussions"
        val, problem = self.transport.survey(
            [f"projects/{self._project()}/merge_requests/{number}/approvals"], cwd=self.root
        )
        if problem:
            return (), problem
        # Simplification: map approved status to a review verdict
        if not isinstance(val, dict):
            return (), "Approvals response is not an object"
        return (
            (
                ForgeReview(
                    id="approval",
                    author="system",
                    verdict="APPROVED",
                    body="Approved via GitLab approvals",
                ),
            )
            if val.get("approved", False)
            else ()
        ), ""

    def get_check_results(self, head_sha: str) -> tuple[tuple[CheckResult, ...], str]:
        path = f"projects/{self._project()}/repository/commits/{head_sha}/statuses"
        statuses, problem = self._pages(path)
        if problem:
            return (), problem
        facts = GitLabFacts()
        return tuple(facts.check_result(status, head_sha) for status in statuses), ""

    def secret_names(self) -> tuple[frozenset[str], str]:
        items, problem = self._pages(f"projects/{self._project()}/variables")
        if problem:
            return frozenset(), problem
        return frozenset(str(item["key"]) for item in items if isinstance(item.get("key"), str)), ""

    def tag_target(self, tag: str) -> tuple[str | None, str]:
        path = f"projects/{self._project()}/repository/tags/{quote(tag, safe='')}"
        raw, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, "" if self._absent(problem) else problem
        commit = (raw.get("commit") if isinstance(raw, dict) else None) or {}
        return str(commit.get("id") or "") or None, ""

    def create_tag(self, tag: str, sha: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/repository/tags"
        return self._sent(path, "POST", {"tag_name": tag, "ref": sha})

    def release_by_tag(self, tag: str) -> tuple[ForgeRelease | None, str]:
        path = f"projects/{self._project()}/releases/{quote(tag, safe='')}"
        raw, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, "" if self._absent(problem) else problem
        if not isinstance(raw, dict):
            return None, f"GitLab answered {path} with something other than an object"
        return (
            ForgeRelease(tag=str(raw.get("tag_name") or tag), name=str(raw.get("name") or "")),
            "",
        )

    def create_release(
        self, tag: str, *, target: str, title: str, generate_notes: bool
    ) -> tuple[ForgeRelease | None, str]:
        if generate_notes:
            reason = "GitLab has no release-notes generator; ask for a release without them"
            return None, NotSupported(ForgeKind.GITLAB, "generate_notes", reason).problem
        payload = {"tag_name": tag, "ref": target, "name": title}
        done, problem = self._sent(f"projects/{self._project()}/releases", "POST", payload)
        if not done:
            return None, problem
        return ForgeRelease(tag=tag, name=title), ""

    def set_protected_ref(self, ref: str, protected: bool) -> tuple[bool, str]:
        # GitLab: /projects/:id/protected_branches
        if protected:
            _, problem = self.transport.survey(
                [
                    f"projects/{self._project()}/protected_branches",
                    "POST",
                    json.dumps({"name": ref}),
                ],
                cwd=self.root,
            )
        else:
            _, problem = self.transport.survey(
                [f"projects/{self._project()}/protected_branches/{ref}", "DELETE", ""],
                cwd=self.root,
            )
        if problem:
            return False, problem
        return True, ""

    def get_protected_refs(self) -> tuple[frozenset[str], str]:
        val, problem = self.transport.survey(
            [f"projects/{self._project()}/protected_branches"], cwd=self.root
        )
        if problem:
            return frozenset(), problem
        if not isinstance(val, list):
            return frozenset(), "Expected list of protected branches"
        return frozenset(str(b.get("name", "")) for b in val if isinstance(b, dict)), ""

    def repository_name(self) -> tuple[str, str]:
        if self.repository:
            return self.repository, ""
        remedy = "set [platform] repository, or give the clone an origin remote"
        return "", f"no GitLab repository is named: {remedy}"

    def delete_branch(self, branch: str) -> tuple[bool, str]:
        branch_path = quote(branch, safe="")
        path = f"projects/{self._project()}/repository/branches/{branch_path}"
        _, problem = self.transport.survey([path, "DELETE", ""], cwd=self.root)
        if problem:
            return False, problem
        return True, ""

    def _project(self) -> str:
        return quote(self.repository, safe="")

    def _pages(self, path: str, *, most: int | None = None) -> tuple[list[dict[str, Any]], str]:
        """Every object of a paged listing (the first `most` of them), and a problem.

        GitLab caps `per_page` at 100, and a page shorter than `page_size` raw items is the
        last one.
        """
        separator = "&" if "?" in path else "?"
        items: list[dict[str, Any]] = []
        for page in range(1, self.max_pages + 1):
            paged = f"{path}{separator}page={page}&per_page={self.page_size}"
            value, problem = self.transport.survey([paged], cwd=self.root)
            if problem:
                return [], problem
            if not isinstance(value, list):
                return [], f"GitLab answered {path} with something other than a list"
            items.extend(item for item in value if isinstance(item, dict))
            if most is not None and len(items) >= most:
                return items[:most], ""
            if len(value) < self.page_size:
                return items, ""
        incomplete = f"GitLab listed more than {self.max_pages} pages of {path}"
        return [], f"{incomplete}; the listing is incomplete"

    def _absent(self, problem: str) -> bool:
        """Whether `problem` is the transport's 404 sentence: the forge says it is not there."""
        return problem.startswith("GitLab API error 404:")

    def change_request_facts(
        self, number: int, *, fields: Sequence[str] = ()
    ) -> tuple[dict[str, Any] | None, str]:
        del fields  # Every fact is read from the same requests, whichever is wanted.
        mr, statuses, approvals, problem = self._merge_request_reads(number)
        if problem:
            return None, problem
        return GitLabFacts().change_request(mr, statuses, approvals), ""

    def change_request_with_thread(self, number: int) -> tuple[dict[str, Any] | None, str]:
        mr, statuses, approvals, problem = self._merge_request_reads(number)
        if problem:
            return None, problem
        notes_path = f"projects/{self._project()}/merge_requests/{number}/notes?sort=asc"
        notes, problem = self._pages(notes_path)
        if problem:
            return None, problem
        source: dict[str, Any] = {}
        source_id = mr.get("source_project_id")
        if source_id != mr.get("target_project_id"):
            found, problem = self._object(f"projects/{source_id}")
            if found is None:
                return None, problem
            source = found
        return GitLabFacts().threaded(mr, statuses, approvals, notes, source), ""

    def _object(self, path: str) -> tuple[dict[str, Any] | None, str]:
        """The one JSON object the forge answers `path` with, and a problem."""
        value, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, f"GitLab answered {path} with something other than an object"
        return value, ""

    def _merge_request_reads(
        self, number: int
    ) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any], str]:
        """A merge request, its head's commit statuses and its approvals, and a problem."""
        project = self._project()
        mr, problem = self._object(f"projects/{project}/merge_requests/{number}")
        if mr is None:
            return {}, [], {}, problem
        sha = str(mr.get("sha") or "")
        statuses_path = f"projects/{project}/repository/commits/{sha}/statuses"
        statuses, problem = self._pages(statuses_path)
        if problem:
            return {}, [], {}, problem
        approvals_path = f"projects/{project}/merge_requests/{number}/approvals"
        approvals, problem = self._object(approvals_path)
        if approvals is None:
            return {}, [], {}, problem
        return mr, statuses, approvals, ""

    def change_request_text(self, number: int) -> tuple[tuple[str, str] | None, str]:
        path = f"projects/{self._project()}/merge_requests/{number}"
        mr, problem = self._object(path)
        if mr is None:
            return None, problem
        return (str(mr.get("title") or ""), str(mr.get("description") or "")), ""

    def change_request_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        notes_path = f"projects/{self._project()}/merge_requests/{number}/notes?sort=asc"
        notes, problem = self._pages(notes_path)
        if problem:
            return (), problem
        bodies = tuple(
            str(note.get("body") or "") for note in notes if note.get("system") is not True
        )
        return bodies, ""

    def changed_paths(self, number: int) -> tuple[tuple[tuple[str, ...], int] | None, str]:
        diffs_path = f"projects/{self._project()}/merge_requests/{number}/diffs"
        diffs, problem = self._pages(diffs_path)
        if problem:
            return None, problem
        paths: list[str] = []
        for entry in diffs:
            new_path = entry.get("new_path")
            if not isinstance(new_path, str) or not new_path:
                return None, "GitLab listed a changed file without a path"
            paths.append(new_path)
            old_path = entry.get("old_path")
            renamed = bool(entry.get("renamed_file"))
            if renamed and isinstance(old_path, str) and old_path and old_path != new_path:
                paths.append(old_path)
        return (tuple(paths), len(diffs)), ""

    def open_change_request_numbers(self, *, base: str) -> tuple[tuple[int, ...], str]:
        target = quote(base, safe="")
        path = f"projects/{self._project()}/merge_requests?state=opened&target_branch={target}"
        rows, problem = self._pages(path)
        if problem:
            return (), problem
        return tuple(sorted(row["iid"] for row in rows if isinstance(row.get("iid"), int))), ""

    def open_change_request_between(self, *, base: str, head: str) -> tuple[int | None, str]:
        target, source = quote(base, safe=""), quote(head, safe="")
        query = f"state=opened&target_branch={target}&source_branch={source}"
        rows, problem = self._pages(f"projects/{self._project()}/merge_requests?{query}")
        if problem:
            return None, problem
        iids = [
            row["iid"]
            for row in rows
            if isinstance(row.get("iid"), int)
            and row.get("source_project_id") == row.get("target_project_id")
        ]
        return (min(iids), "") if iids else (None, "")

    def labelled_open_change_request_numbers(self, *, label: str) -> tuple[tuple[int, ...], str]:
        wanted = quote(label, safe="")
        path = f"projects/{self._project()}/merge_requests?state=opened&labels={wanted}"
        rows, problem = self._pages(path)
        if problem:
            return (), problem
        return tuple(sorted(row["iid"] for row in rows if isinstance(row.get("iid"), int))), ""

    def open_change_request_branches(self, *, limit: int) -> tuple[tuple[ChangeRequest, ...], str]:
        path = f"projects/{self._project()}/merge_requests?state=opened"
        rows, problem = self._pages(path, most=limit)
        if problem:
            return (), problem
        facts = GitLabFacts()
        requests = tuple(
            facts.branch_request(row) for row in rows if isinstance(row.get("iid"), int)
        )
        return requests, ""

    def wait_for_checks(
        self, number: int, *, interval_seconds: int, timeout_seconds: int
    ) -> tuple[bool, str]:
        if interval_seconds < 1:
            return False, f"checks cannot be polled every {interval_seconds} seconds"
        rounds = max(1, timeout_seconds // interval_seconds)
        for round_number in range(rounds):
            if round_number:
                self.sleep(interval_seconds)
            request, problem = self.transport.survey(
                [f"projects/{self._project()}/merge_requests/{number}"], cwd=self.root
            )
            if problem:
                return False, problem
            pipeline = request.get("head_pipeline") if isinstance(request, dict) else None
            if not isinstance(pipeline, dict):
                return False, "no pipeline ran on the merge request's head"
            status = pipeline.get("status")
            if status == "success":
                return True, ""
            if status in {"failed", "canceled", "skipped"}:
                return False, f"the head pipeline ended {status}"
        return False, f"checks did not settle within {timeout_seconds} seconds"

    def _sent(self, path: str, method: str, payload: dict[str, Any] | None) -> tuple[bool, str]:
        body = "" if payload is None else json.dumps(payload)
        _, problem = self.transport.survey([path, method, body], cwd=self.root)
        return (False, problem) if problem else (True, "")

    def mark_ready(self, number: int) -> tuple[bool, str]:
        path = f"projects/{self._project()}/merge_requests/{number}"
        request, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return False, problem
        if not isinstance(request, dict):
            return False, f"GitLab did not answer merge request {number} as an object"
        title = str(request.get("title") or "")
        stripped = GitLabForge._DRAFT_PREFIX.sub("", title, count=1)
        if stripped == title and not request.get("draft"):
            return True, ""
        return self._sent(path, "PUT", {"title": stripped})

    def close_change_request(self, number: int) -> tuple[bool, str]:
        path = f"projects/{self._project()}/merge_requests/{number}"
        return self._sent(path, "PUT", {"state_event": "close"})

    def comment_on_change_request(self, number: int, body: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/merge_requests/{number}/notes"
        return self._sent(path, "POST", {"body": body})

    def update_change_request_branch(self, number: int) -> tuple[bool, str]:
        reason = (
            "GitLab can only rebase a merge request's source branch server-side, which rewrites it"
        )
        verb = "update_change_request_branch"
        return False, NotSupported(ForgeKind.GITLAB, verb, reason).problem

    def fork_clone_url(self, owner: str, name: str) -> tuple[str, str]:
        if not owner or not name:
            return "", "the change request names no fork repository"
        return f"https://{self.host}/{owner}/{name}.git", ""

    def update_change_request(self, number: int, *, title: str, body: str) -> tuple[bool, str]:
        payload = {"title": title, "description": body}
        _, problem = self.transport.survey(
            [f"projects/{self._project()}/merge_requests/{number}", "PUT", json.dumps(payload)],
            cwd=self.root,
        )
        return (False, problem) if problem else (True, "")

    def merge_change_request(
        self,
        number: int,
        *,
        method: str,
        commit_body: str | None = None,
        bypass_rules: bool = False,
    ) -> tuple[bool, str]:
        if method == "rebase":
            refusal = NotSupported(
                ForgeKind.GITLAB,
                "merge_change_request(method='rebase')",
                "GitLab sets the merge method per project, not per merge",
            )
            return False, refusal.problem
        if bypass_rules:
            refusal = NotSupported(
                ForgeKind.GITLAB,
                "merge_change_request(bypass_rules=True)",
                "GitLab has no per-merge override of approval rules",
            )
            return False, refusal.problem
        if method not in {"squash", "merge"}:
            return False, f"GitLab cannot merge with method {method!r}"
        payload: dict[str, Any] = {"squash": method == "squash"}
        if commit_body is not None:
            message = "squash_commit_message" if method == "squash" else "merge_commit_message"
            payload[message] = commit_body
        path = f"projects/{self._project()}/merge_requests/{number}/merge"
        _, problem = self.transport.survey([path, "PUT", json.dumps(payload)], cwd=self.root)
        return (False, problem) if problem else (True, "")

    def create_change_request(
        self, *, base: str, head: str, title: str, body: str, draft: bool = False
    ) -> tuple[int | None, str]:
        payload = {
            "source_branch": head,
            "target_branch": base,
            # GitLab reads a merge request's draft state from its title.
            "title": f"Draft: {title}" if draft else title,
            "description": body,
        }
        value, problem = self.transport.survey(
            [f"projects/{self._project()}/merge_requests", "POST", json.dumps(payload)],
            cwd=self.root,
        )
        if problem:
            return None, problem
        number = value.get("iid") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "GitLab opened a merge request but did not answer its number"
        return number, ""

    def add_label(self, number: int, label: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/merge_requests/{number}"
        return self._sent(path, "PUT", {"add_labels": label})

    def remove_label(self, number: int, label: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/merge_requests/{number}"
        return self._sent(path, "PUT", {"remove_labels": label})

    def create_label(
        self, name: str, *, colour: str, description: str, update_existing: bool
    ) -> tuple[bool, str]:
        fields = {"color": f"#{colour}", "description": description}
        created, problem = self._sent(
            f"projects/{self._project()}/labels", "POST", {"name": name, **fields}
        )
        if created:
            return True, ""
        if update_existing and problem.startswith("GitLab API error 409"):
            path = f"projects/{self._project()}/labels/{quote(name, safe='')}"
            return self._sent(path, "PUT", fields)
        return False, problem

    def comment_on_issue(self, number: int, body: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/issues/{number}/notes"
        return self._sent(path, "POST", {"body": body})

    def create_issue_comment(self, number: int, body: str) -> tuple[str, str]:
        reason = "GitLab numbers issues and merge requests separately, so a bare number names no single thread"
        return "", NotSupported(ForgeKind.GITLAB, "create_issue_comment", reason).problem

    def update_comment(self, comment: Mapping[str, Any], body: str) -> tuple[bool, str]:
        note_id = str(comment.get("id") or "")
        kind = str(comment.get("noteable_type") or "")
        iid = str(comment.get("noteable_iid") or "")
        if not (note_id and kind and iid):
            return False, "comment has no ID"
        collection = "merge_requests" if kind == "MergeRequest" else "issues"
        path = f"projects/{self._project()}/{collection}/{iid}/notes/{note_id}"
        return self._sent(path, "PUT", {"body": body})

    def issue_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        path = f"projects/{self._project()}/issues/{number}"
        raw, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, problem
        if not isinstance(raw, dict):
            return None, f"GitLab answered {path} with something other than an object"
        notes, problem = self._pages(f"{path}/notes?sort=asc")
        if problem:
            return None, problem
        return GitLabFacts().issue(raw, notes), ""

    def subject_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        reason = "GitLab numbers issues and merge requests separately, so a bare number names no single thread"
        return None, NotSupported(ForgeKind.GITLAB, "subject_facts", reason).problem

    def open_issues(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        project = self._project()
        issues, problem = self._pages(f"projects/{project}/issues?state=opened", most=limit)
        if problem:
            return (), problem
        facts = []
        for raw in issues:
            notes, problem = self._pages(f"projects/{project}/issues/{raw['iid']}/notes?sort=asc")
            if problem:
                return (), problem
            facts.append(GitLabFacts().issue(raw, notes))
        return tuple(facts), ""

    def open_issue_bodies(self) -> tuple[tuple[dict[str, Any], ...], str]:
        rows, problem = self._pages(self._open_issue_path())
        return tuple(
            {"number": int(row["iid"]), "body": str(row.get("description") or "")} for row in rows
        ), problem

    def open_issue_summaries(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        rows, problem = self._pages(self._open_issue_path(), most=limit)
        return tuple(
            {
                "number": int(row["iid"]),
                "title": str(row.get("title") or ""),
                "body": str(row.get("description") or ""),
                "labels": [{"name": str(label)} for label in row.get("labels") or []],
                "createdAt": str(row.get("created_at") or ""),
            }
            for row in rows
        ), problem

    def _open_issue_path(self) -> str:
        return f"projects/{self._project()}/issues?state=opened"

    def issue_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        path = f"projects/{self._project()}/issues/{number}/notes?sort=asc"
        notes, problem = self._pages(path)
        return tuple(str(n.get("body") or "") for n in notes if not n.get("system")), problem

    def create_issue(self, title: str, body: str, labels: Sequence[str]) -> tuple[int | None, str]:
        payload = {"title": title, "description": body}
        if labels:
            payload["labels"] = ",".join(labels)
        path = f"projects/{self._project()}/issues"
        value, problem = self.transport.survey([path, "POST", json.dumps(payload)], cwd=self.root)
        if problem:
            return None, problem
        number = value.get("iid") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "GitLab did not name the issue it opened"
        return number, ""

    def update_issue(self, number: int, title: str, body: str) -> tuple[bool, str]:
        path = f"projects/{self._project()}/issues/{number}"
        return self._sent(path, "PUT", {"title": title, "description": body})

    def close_issue(self, number: int) -> tuple[bool, str]:
        path = f"projects/{self._project()}/issues/{number}"
        return self._sent(path, "PUT", {"state_event": "close"})

    def edit_issue_labels(
        self, number: int, *, add: Sequence[str], remove: Sequence[str]
    ) -> tuple[bool, str]:
        changes = {}
        if add:
            changes["add_labels"] = ",".join(add)
        if remove:
            changes["remove_labels"] = ",".join(remove)
        return self._sent(f"projects/{self._project()}/issues/{number}", "PUT", changes)

    def review_comment(self, number: int, comment_id: str) -> tuple[dict[str, Any] | None, str]:
        path = f"projects/{self._project()}/merge_requests/{number}/notes/{comment_id}"
        note, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, problem
        if not isinstance(note, dict):
            return None, f"GitLab answered {path} with something other than an object"
        url = f"https://{self.host}/{self.repository}/-/merge_requests/{number}"
        return GitLabFacts().review_comment(note, url), ""

    def review_thread_page(self, head_ref: str, cursor: str) -> tuple[dict[str, Any], str]:
        # GitLab answers every discussion at once, so `cursor` is ignored.
        project = self._project()
        branch = quote(head_ref, safe="")
        requests, problem = self._pages(
            f"projects/{project}/merge_requests?state=opened&source_branch={branch}"
        )
        if problem:
            return {}, problem
        numbers = tuple(sorted(int(request["iid"]) for request in requests))[:2]
        if not numbers:
            return GitLabFacts().thread_page((), []), ""
        discussions, problem = self._pages(
            f"projects/{project}/merge_requests/{numbers[0]}/discussions"
        )
        if problem:
            return {}, problem
        return GitLabFacts().thread_page(numbers, discussions), ""

    def branch_rules(self, name: str, branch: str) -> tuple[dict[str, Any] | None, str]:
        return None, self._no_branch_rules()

    def branch_access(self, branch: str) -> tuple[BranchAccess | None, str]:
        reason = "GitLab states push access per branch, not whether this identity may merge into it"
        return None, NotSupported(ForgeKind.GITLAB, "branch_access", reason).problem

    def token_scopes(self) -> tuple[frozenset[str] | None, str]:
        token, problem = self.transport.survey(["personal_access_tokens/self"], cwd=self.root)
        if problem:
            return None, problem
        scopes = token.get("scopes") if isinstance(token, dict) else None
        if not isinstance(scopes, list):
            return None, "GitLab answered no scope list for this token"
        return frozenset(str(scope) for scope in scopes), ""

    def create_branch_rules(self, document: dict[str, Any]) -> tuple[bool, str]:
        return False, self._no_branch_rules()

    def update_branch_rules(self, rules_id: str, document: dict[str, Any]) -> tuple[bool, str]:
        return False, self._no_branch_rules()

    @staticmethod
    def _no_branch_rules() -> str:
        reason = (
            "GitLab expresses protection as protected branches plus paid-tier approval and "
            "push rules, which vibey-gh does not map rulesets onto"
        )
        return NotSupported(ForgeKind.GITLAB, "branch rules", reason).problem
