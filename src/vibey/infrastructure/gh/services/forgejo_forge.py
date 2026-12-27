# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Forgejo forge adapter: the forge-neutral verbs, spoken as REST API calls.

Implements `vibey.infrastructure.gh.services.interfaces.forge_adapter_interface` on the `ForgejoTransport`.
"""

from __future__ import annotations

import json
import re
import sys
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
from vibey.infrastructure.gh.services.forgejo_branch_rules import ForgejoBranchRules
from vibey.infrastructure.gh.services.forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.services.forgejo_restore import ForgejoRestore
from vibey.infrastructure.gh.services.forgejo_transport import ForgejoTransport
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_branch_rules_interface import (
    ForgejoBranchRulesInterface,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_forge_interface import (
    ForgejoForgeInterface,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_restore_interface import (
    ForgejoRestoreInterface,
)
from vibey.infrastructure.gh.services.not_supported import NotSupported


@dataclass(frozen=True)
class ForgejoForge(ForgejoForgeInterface, ForgeAdapterInterface):
    """One Forgejo repository, reached through `ForgejoTransport`."""

    root: WorkingDirectory
    repository: str = ""
    transport: ForgeTransportInterface = field(default_factory=ForgejoTransport)
    page_size: int = 50
    max_pages: int = 100
    host: str = "forgejo.local"
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False, compare=False)
    wip_prefixes: tuple[str, ...] = ("WIP:", "[WIP]")
    rules: ForgejoBranchRulesInterface = field(default_factory=ForgejoBranchRules)

    def for_repository(self, repository: str) -> ForgejoForge:
        return replace(self, repository=repository)

    def restore_target(self, *, per_page: int) -> ForgejoRestoreInterface:
        return ForgejoRestore(self.root, self.repository, self.transport, per_page=per_page)

    def list_artifacts(
        self,
        forge_class: str,
        since: str | None = None,
        page: int = 1,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], str]:
        paths = {
            "issue": f"repos/{self._repository()}/issues",
            "change-request": f"repos/{self._repository()}/pulls",
            "release": f"repos/{self._repository()}/releases",
            "label": f"repos/{self._repository()}/labels",
            "comment": f"repos/{self._repository()}/issues/comments",
        }
        path = paths.get(forge_class)
        if path is None:
            return [], f"Forgejo adapter does not support artifact class {forge_class!r}"
        query = f"?page={page}&limit={limit}"
        if forge_class in ("issue", "change-request"):
            # Forgejo lists only open ones unless asked; a capture holds every state.
            query += "&state=all"
        if since:
            query += f"&updated_after={since}"
        value, problem = self.transport.survey([path + query], cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(value, list):
            return [], "Expected list of artifacts"
        return [item for item in value if isinstance(item, dict)], ""

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        # Forgejo/Gitea: /repos/{owner}/{repo}/pulls
        pulls, problem = self._pages(f"repos/{self._repository()}/pulls?state=open", most=limit)
        heads = frozenset(
            head for pull in pulls if isinstance(head := pull.get("head", {}).get("ref", ""), str)
        )
        return heads, problem

    def delivery_issues(self, *, limit: int) -> tuple[tuple[IssueObservation, ...], str]:
        path = f"repos/{self._repository()}/issues?state=all&type=issues"
        rows, problem = self._pages(path, most=limit)
        return DeliverySources.issues([self._delivery_row(row) for row in rows]), problem

    def delivery_change_requests(
        self, *, limit: int
    ) -> tuple[tuple[PullRequestObservation, ...], str]:
        rows, problem = self._pages(f"repos/{self._repository()}/pulls?state=all", most=limit)
        return DeliverySources.pull_requests([self._delivery_row(row) for row in rows]), problem

    @staticmethod
    def _delivery_row(row: Mapping[str, Any]) -> dict[str, Any]:
        """One listed object in the shape the forecast reads: a merged one says `MERGED`."""
        merged = row.get("merged_at")
        return {
            "number": row.get("number"),
            "state": "MERGED" if merged else str(row.get("state", "")).upper(),
            "mergedAt": merged,
            "labels": row.get("labels"),
        }

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        # Forgejo/Gitea: /repos/{owner}/{repo}/releases
        rows, problem = self._pages(f"repos/{self._repository()}/releases", most=limit)
        releases = tuple(
            ForgeRelease(
                tag=str(row.get("tag_name", "")),
                name=str(row.get("name", "")),
                draft=bool(row.get("draft")),
            )
            for row in rows
        )
        return releases, problem

    def get_change_request(self, number: int) -> tuple[ChangeRequest | None, str]:
        val, problem = self.transport.survey(
            [f"repos/{self._repository()}/pulls/{number}"], cwd=self.root
        )
        if problem:
            return None, problem
        if not isinstance(val, dict):
            return None, f"Expected object for PR {number}"
        return (
            ChangeRequest(
                number=int(val.get("number", 0)),
                head_ref=str(val.get("head", {}).get("ref", "")),
                head_sha=str(val.get("head", {}).get("sha", "")),
                base_ref=str(val.get("base", {}).get("ref", "")),
                title=str(val.get("title", "")),
                body=str(val.get("body", "")),
                state=str(val.get("state", "")),
            ),
            "",
        )

    def get_issue(self, number: int) -> tuple[ForgeIssue | None, str]:
        val, problem = self.transport.survey(
            [f"repos/{self._repository()}/issues/{number}"], cwd=self.root
        )
        if problem:
            return None, problem
        if not isinstance(val, dict):
            return None, f"Expected object for issue {number}"
        return (
            ForgeIssue(
                number=int(val.get("number", 0)),
                title=str(val.get("title", "")),
                body=str(val.get("body", "")),
                state=str(val.get("state", "")),
            ),
            "",
        )

    def get_issue_thread(self, number: int) -> tuple[tuple[ForgeComment, ...], str]:
        # Forgejo keeps a pull request's conversation under issues/{index}/comments too.
        comments, problem = self._comments(number)
        if problem:
            return (), problem
        thread: list[ForgeComment] = []
        for comment in comments:
            user = comment.get("user") or {}
            author = str(user.get("login") or user.get("username") or "")
            thread.append(
                ForgeComment(
                    id=str(comment.get("id", "")),
                    author=author,
                    body=str(comment.get("body", "")),
                )
            )
        return tuple(thread), ""

    def get_reviews(self, number: int) -> tuple[tuple[ForgeReview, ...], str]:
        # Forgejo reviews are simpler; we can check for approval status
        _, problem = self.transport.survey(
            [f"repos/{self._repository()}/pulls/{number}"], cwd=self.root
        )
        if problem:
            return (), problem
        # Simplification: use the PR state or specific approval fields if available
        return (), ""

    def get_check_results(self, head_sha: str) -> tuple[tuple[CheckResult, ...], str]:
        path = f"repos/{self._repository()}/commits/{head_sha}/statuses"
        statuses, problem = self._pages(path)
        if problem:
            return (), problem
        facts = ForgejoFacts()
        return tuple(facts.check_result(status, head_sha) for status in statuses), ""

    def secret_names(self) -> tuple[frozenset[str], str]:
        items, problem = self._pages(f"repos/{self._repository()}/actions/secrets")
        if problem:
            return frozenset(), problem
        return (
            frozenset(str(item["name"]) for item in items if isinstance(item.get("name"), str)),
            "",
        )

    def tag_target(self, tag: str) -> tuple[str | None, str]:
        wanted = f"refs/tags/{tag}"
        raw, problem = self.transport.survey(
            [f"repos/{self._repository()}/git/refs/tags/{tag}"], cwd=self.root
        )
        if problem:
            return None, "" if self._absent(problem) else problem
        # Forgejo prefix-matches the ref, so `v1` also answers `v10`: only an exact ref counts.
        for entry in raw if isinstance(raw, list) else [raw]:
            if isinstance(entry, dict) and entry.get("ref") == wanted:
                sha = str((entry.get("object") or {}).get("sha") or "")
                return sha or None, ""
        return None, ""

    def create_tag(self, tag: str, sha: str) -> tuple[bool, str]:
        return self._sent(
            f"repos/{self._repository()}/tags", "POST", {"tag_name": tag, "target": sha}
        )

    def release_by_tag(self, tag: str) -> tuple[ForgeRelease | None, str]:
        path = f"repos/{self._repository()}/releases/tags/{quote(tag, safe='')}"
        raw, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, "" if self._absent(problem) else problem
        if not isinstance(raw, dict):
            return None, f"Forgejo answered {path} with something other than an object"
        found = ForgeRelease(
            tag=str(raw.get("tag_name") or tag),
            name=str(raw.get("name") or ""),
            draft=bool(raw.get("draft")),
        )
        return found, ""

    def create_release(
        self, tag: str, *, target: str, title: str, generate_notes: bool
    ) -> tuple[ForgeRelease | None, str]:
        if generate_notes:
            reason = "Forgejo has no release-notes generator; ask for a release without them"
            return None, NotSupported(ForgeKind.FORGEJO, "generate_notes", reason).problem
        payload = {
            "tag_name": tag,
            "target_commitish": target,
            "name": title,
            "body": "",
            "draft": False,
            "prerelease": False,
        }
        done, problem = self._sent(f"repos/{self._repository()}/releases", "POST", payload)
        if not done:
            return None, problem
        return ForgeRelease(tag=tag, name=title), ""

    def set_protected_ref(self, ref: str, protected: bool) -> tuple[bool, str]:
        if protected:
            _, problem = self.transport.survey(
                [
                    f"repos/{self._repository()}/branch_protections",
                    "POST",
                    json.dumps({"branch": ref}),
                ],
                cwd=self.root,
            )
        else:
            _, problem = self.transport.survey(
                [f"repos/{self._repository()}/branch_protections/{ref}", "DELETE", ""],
                cwd=self.root,
            )
        if problem:
            return False, problem
        return True, ""

    def get_protected_refs(self) -> tuple[frozenset[str], str]:
        val, problem = self.transport.survey(
            [f"repos/{self._repository()}/branch_protections"], cwd=self.root
        )
        if problem:
            return frozenset(), problem
        if not isinstance(val, list):
            return frozenset(), "Expected list of protected branches"
        return frozenset(str(b.get("branch", "")) for b in val if isinstance(b, dict)), ""

    def repository_name(self) -> tuple[str, str]:
        if self.repository:
            return self.repository, ""
        remedy = "set [platform] repository, or give the clone an origin remote"
        return "", f"no Forgejo repository is named: {remedy}"

    def delete_branch(self, branch: str) -> tuple[bool, str]:
        branch_path = quote(branch, safe="/")
        path = f"repos/{self._repository()}/branches/{branch_path}"
        _, problem = self.transport.survey([path, "DELETE", ""], cwd=self.root)
        if problem:
            return False, problem
        return True, ""

    def _repository(self) -> str:
        return quote(self.repository, safe="/")

    def _pages(self, path: str, *, most: int | None = None) -> tuple[list[dict[str, Any]], str]:
        """Every object of a paged listing (the first `most` of them), and a problem.

        Forgejo caps `limit` at its own `[api] MAX_RESPONSE_ITEMS`, so a page shorter than
        `page_size` may not be the last one: only an empty page ends the listing.
        """
        separator = "&" if "?" in path else "?"
        items: list[dict[str, Any]] = []
        for page in range(1, self.max_pages + 1):
            paged = f"{path}{separator}page={page}&limit={self.page_size}"
            value, problem = self.transport.survey([paged], cwd=self.root)
            if problem:
                return [], problem
            if not isinstance(value, list):
                return [], f"Forgejo answered {path} with something other than a list"
            if not value:
                return items, ""
            items.extend(item for item in value if isinstance(item, dict))
            if most is not None and len(items) >= most:
                return items[:most], ""
        incomplete = f"Forgejo listed more than {self.max_pages} pages of {path}"
        return [], f"{incomplete}; the listing is incomplete"

    def _comments(self, number: int) -> tuple[list[dict[str, Any]], str]:
        """An issue's comments, in ONE request: Forgejo's issues/{index}/comments takes no
        page or limit and answers every comment at once (see get_issue_thread)."""
        path = f"repos/{self._repository()}/issues/{number}/comments"
        value, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(value, list):
            return [], f"Forgejo answered {path} with something other than a list"
        return [item for item in value if isinstance(item, dict)], ""

    def _absent(self, problem: str) -> bool:
        """Whether `problem` is the transport's 404 sentence: the forge says it is not there."""
        return problem.startswith("Forgejo API error 404:")

    def change_request_facts(
        self, number: int, *, fields: Sequence[str] = ()
    ) -> tuple[dict[str, Any] | None, str]:
        del fields  # Every fact is read from the same requests, whichever is wanted.
        pull, statuses, reviews, problem = self._pull_reads(number)
        if problem:
            return None, problem
        return ForgejoFacts().change_request(pull, statuses, reviews), ""

    def change_request_with_thread(self, number: int) -> tuple[dict[str, Any] | None, str]:
        pull, statuses, reviews, problem = self._pull_reads(number)
        if problem:
            return None, problem
        # ONE request, never _pages: Forgejo's issues/{index}/comments takes no page or limit
        # and answers every comment at once.
        comments, problem = self._comments(number)
        if problem:
            return None, problem
        return ForgejoFacts().threaded(pull, statuses, reviews, comments), ""

    def _object(self, path: str) -> tuple[dict[str, Any] | None, str]:
        """The one JSON object the forge answers `path` with, and a problem."""
        value, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, f"Forgejo answered {path} with something other than an object"
        return value, ""

    def _pull_reads(
        self, number: int
    ) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], str]:
        """A pull request, its head's commit statuses and its reviews, and a problem."""
        repository = self._repository()
        pull, problem = self._object(f"repos/{repository}/pulls/{number}")
        if pull is None:
            return {}, [], [], problem
        sha = str((pull.get("head") or {}).get("sha") or "")
        statuses, problem = self._pages(f"repos/{repository}/commits/{sha}/statuses")
        if problem:
            return {}, [], [], problem
        reviews, problem = self._pages(f"repos/{repository}/pulls/{number}/reviews")
        if problem:
            return {}, [], [], problem
        return pull, statuses, reviews, ""

    def change_request_text(self, number: int) -> tuple[tuple[str, str] | None, str]:
        pull, problem = self._object(f"repos/{self._repository()}/pulls/{number}")
        if pull is None:
            return None, problem
        return (str(pull.get("title") or ""), str(pull.get("body") or "")), ""

    def change_request_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        # ONE request, never _pages: Forgejo's issues/{index}/comments takes no page or limit
        # and answers every comment at once.
        comments, problem = self._comments(number)
        if problem:
            return (), problem
        return tuple(str(comment.get("body") or "") for comment in comments), ""

    def changed_paths(self, number: int) -> tuple[tuple[tuple[str, ...], int] | None, str]:
        files, problem = self._pages(f"repos/{self._repository()}/pulls/{number}/files")
        if problem:
            return None, problem
        paths: list[str] = []
        for entry in files:
            name = entry.get("filename")
            if not isinstance(name, str) or not name:
                return None, "Forgejo listed a changed file without a filename"
            paths.append(name)
            previous = entry.get("previous_filename")
            if isinstance(previous, str) and previous:
                paths.append(previous)
        return (tuple(paths), len(files)), ""

    def _open_pulls(self) -> tuple[list[dict[str, Any]], str]:
        pulls, problem = self._pages(f"repos/{self._repository()}/pulls?state=open")
        if problem:
            return [], problem
        return [pull for pull in pulls if isinstance(pull.get("number"), int)], ""

    def open_change_request_numbers(self, *, base: str) -> tuple[tuple[int, ...], str]:
        pulls, problem = self._open_pulls()
        if problem:
            return (), problem
        numbers = [p["number"] for p in pulls if (p.get("base") or {}).get("ref") == base]
        return tuple(sorted(numbers)), ""

    def open_change_request_between(self, *, base: str, head: str) -> tuple[int | None, str]:
        pulls, problem = self._open_pulls()
        if problem:
            return None, problem
        numbers: list[int] = []
        for pull in pulls:
            into = pull.get("base") or {}
            source = pull.get("head") or {}
            if into.get("ref") != base or source.get("ref") != head:
                continue
            if source.get("repo_id") == into.get("repo_id"):
                numbers.append(pull["number"])
        return (min(numbers), "") if numbers else (None, "")

    def labelled_open_change_request_numbers(self, *, label: str) -> tuple[tuple[int, ...], str]:
        pulls, problem = self._open_pulls()
        if problem:
            return (), problem
        numbers = [
            pull["number"]
            for pull in pulls
            if any(
                isinstance(tag, dict) and tag.get("name") == label
                for tag in pull.get("labels") or []
            )
        ]
        return tuple(sorted(numbers)), ""

    def open_change_request_branches(self, *, limit: int) -> tuple[tuple[ChangeRequest, ...], str]:
        path = f"repos/{self._repository()}/pulls?state=open"
        pulls, problem = self._pages(path, most=limit)
        if problem:
            return (), problem
        facts = ForgejoFacts()
        requests = tuple(
            facts.branch_request(pull) for pull in pulls if isinstance(pull.get("number"), int)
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
            pull, problem = self.transport.survey(
                [f"repos/{self._repository()}/pulls/{number}"], cwd=self.root
            )
            if problem:
                return False, problem
            head = pull.get("head") if isinstance(pull, dict) else None
            sha = head.get("sha") if isinstance(head, dict) else None
            if not isinstance(sha, str) or not sha:
                return False, f"Forgejo did not answer the head of pull request {number}"
            status, problem = self.transport.survey(
                [f"repos/{self._repository()}/commits/{sha}/status"], cwd=self.root
            )
            if problem:
                return False, problem
            combined: dict[str, Any] = status if isinstance(status, dict) else {}
            state = combined.get("state")
            if state == "success":
                return True, ""
            if state in {"failure", "error"}:
                return False, f"checks on {sha[:12]} ended {state}"
            if combined.get("total_count") == 0:
                return False, "no checks are reported on the change request's head"
        return False, f"checks did not settle within {timeout_seconds} seconds"

    def _sent(self, path: str, method: str, payload: dict[str, Any] | None) -> tuple[bool, str]:
        body = "" if payload is None else json.dumps(payload)
        _, problem = self.transport.survey([path, method, body], cwd=self.root)
        return (False, problem) if problem else (True, "")

    def mark_ready(self, number: int) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/pulls/{number}"
        pull, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return False, problem
        if not isinstance(pull, dict):
            return False, f"Forgejo did not answer pull request {number} as an object"
        title = str(pull.get("title") or "")
        prefixes = "|".join(re.escape(prefix) for prefix in self.wip_prefixes)
        stripped = re.sub(rf"^\s*(?:{prefixes})\s*", "", title, count=1, flags=re.IGNORECASE)
        if stripped == title and not pull.get("draft"):
            return True, ""
        return self._sent(path, "PATCH", {"title": stripped})

    def close_change_request(self, number: int) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/pulls/{number}"
        return self._sent(path, "PATCH", {"state": "closed"})

    def comment_on_change_request(self, number: int, body: str) -> tuple[bool, str]:
        # A pull request's conversation lives on its issue.
        path = f"repos/{self._repository()}/issues/{number}/comments"
        return self._sent(path, "POST", {"body": body})

    def update_change_request_branch(self, number: int) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/pulls/{number}/update?style=merge"
        return self._sent(path, "POST", None)

    def fork_clone_url(self, owner: str, name: str) -> tuple[str, str]:
        if not owner or not name:
            return "", "the change request names no fork repository"
        return f"https://{self.host}/{owner}/{name}.git", ""

    def update_change_request(self, number: int, *, title: str, body: str) -> tuple[bool, str]:
        payload = {"title": title, "body": body}
        _, problem = self.transport.survey(
            [f"repos/{self._repository()}/pulls/{number}", "PATCH", json.dumps(payload)],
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
        if method not in {"squash", "rebase", "merge"}:
            return False, f"Forgejo cannot merge with method {method!r}"
        payload: dict[str, Any] = {"Do": method, "force_merge": bypass_rules}
        if commit_body is not None:
            payload["MergeMessageField"] = commit_body
        _, problem = self.transport.survey(
            [f"repos/{self._repository()}/pulls/{number}/merge", "POST", json.dumps(payload)],
            cwd=self.root,
        )
        return (False, problem) if problem else (True, "")

    def create_change_request(
        self, *, base: str, head: str, title: str, body: str, draft: bool = False
    ) -> tuple[int | None, str]:
        if draft:
            # Forgejo reads a pull request's draft state from its title.
            title = f"{self.wip_prefixes[0]} {title}"
        payload = {"base": base, "head": head, "title": title, "body": body}
        value, problem = self.transport.survey(
            [f"repos/{self._repository()}/pulls", "POST", json.dumps(payload)], cwd=self.root
        )
        if problem:
            return None, problem
        number = value.get("number") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "Forgejo opened a pull request but did not answer its number"
        return number, ""

    def add_label(self, number: int, label: str) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/issues/{number}/labels"
        return self._sent(path, "POST", {"labels": [label]})

    def remove_label(self, number: int, label: str) -> tuple[bool, str]:
        label_id, problem = self._label_id(label)
        if problem:
            return False, problem
        if label_id is None:
            # A label the repository does not have is already absent from the change request.
            return True, ""
        path = f"repos/{self._repository()}/issues/{number}/labels/{label_id}"
        return self._sent(path, "DELETE", None)

    def create_label(
        self, name: str, *, colour: str, description: str, update_existing: bool
    ) -> tuple[bool, str]:
        label_id, problem = self._label_id(name)
        if problem:
            return False, problem
        fields = {"color": f"#{colour}", "description": description}
        if label_id is None:
            return self._sent(
                f"repos/{self._repository()}/labels", "POST", {"name": name, **fields}
            )
        if not update_existing:
            return False, f"label {name!r} already exists"
        return self._sent(f"repos/{self._repository()}/labels/{label_id}", "PATCH", fields)

    def _label_id(self, name: str) -> tuple[int | None, str]:
        rows, problem = self._pages(f"repos/{self._repository()}/labels")
        if problem:
            return None, problem
        for row in rows:
            if row.get("name") == name and isinstance(row.get("id"), int):
                return row["id"], ""
        return None, ""

    def comment_on_issue(self, number: int, body: str) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/issues/{number}/comments"
        return self._sent(path, "POST", {"body": body})

    def create_issue_comment(self, number: int, body: str) -> tuple[str, str]:
        path = f"repos/{self._repository()}/issues/{number}/comments"
        payload = json.dumps({"body": body})
        value, problem = self.transport.survey([path, "POST", payload], cwd=self.root)
        if problem:
            return "", problem
        if not isinstance(value, dict) or not value.get("id"):
            return "", "Forgejo did not return the new comment's id"
        return str(value["id"]), ""

    def update_comment(self, comment: Mapping[str, Any], body: str) -> tuple[bool, str]:
        comment_id = str(comment.get("id") or "")
        if not comment_id.isdigit():
            return False, "comment has no ID"
        path = f"repos/{self._repository()}/issues/comments/{comment_id}"
        return self._sent(path, "PATCH", {"body": body})

    def _issue_inputs(self, number: int) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
        path = f"repos/{self._repository()}/issues/{number}"
        raw, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return {}, [], problem
        if not isinstance(raw, dict):
            return {}, [], f"Forgejo answered {path} with something other than an object"
        comments, problem = self._issue_comments(number)
        return raw, comments, problem

    def _issue_comments(self, number: int) -> tuple[list[dict[str, Any]], str]:
        # The issue-comments endpoint takes no page or limit and answers every comment at once,
        # so it is read with one call: `_pages` would re-read it until its page cap.
        path = f"repos/{self._repository()}/issues/{number}/comments"
        listing, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(listing, list):
            return [], f"Forgejo answered {path} with something other than a list"
        return [item for item in listing if isinstance(item, dict)], ""

    def issue_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        raw, comments, problem = self._issue_inputs(number)
        if problem:
            return None, problem
        return ForgejoFacts().issue(raw, comments), ""

    def subject_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        raw, comments, problem = self._issue_inputs(number)
        if problem:
            return None, problem
        return ForgejoFacts().subject(raw, comments), ""

    def open_issues(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        issues, problem = self._pages(
            f"repos/{self._repository()}/issues?state=open&type=issues", most=limit
        )
        if problem:
            return (), problem
        facts = []
        for raw in issues:
            comments, problem = self._issue_comments(int(raw["number"]))
            if problem:
                return (), problem
            facts.append(ForgejoFacts().issue(raw, comments))
        return tuple(facts), ""

    def open_issue_bodies(self) -> tuple[tuple[dict[str, Any], ...], str]:
        rows, problem = self._pages(self._open_issue_path())
        return tuple(
            {"number": int(row["number"]), "body": str(row.get("body") or "")} for row in rows
        ), problem

    def open_issue_summaries(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        rows, problem = self._pages(self._open_issue_path(), most=limit)
        return tuple(
            {
                "number": int(row["number"]),
                "title": str(row.get("title") or ""),
                "body": str(row.get("body") or ""),
                "labels": [
                    {"name": str(label.get("name") or "")} for label in row.get("labels") or []
                ],
                "createdAt": str(row.get("created_at") or ""),
            }
            for row in rows
        ), problem

    def _open_issue_path(self) -> str:
        return f"repos/{self._repository()}/issues?state=open&type=issues"

    def issue_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        comments, problem = self._issue_comments(number)
        return tuple(str(comment.get("body") or "") for comment in comments), problem

    def create_issue(self, title: str, body: str, labels: Sequence[str]) -> tuple[int | None, str]:
        payload: dict[str, Any] = {"title": title, "body": body}
        if labels:
            ids: list[int] = []
            for label in labels:
                label_id, problem = self._label_id(label)
                if label_id is None:
                    return None, problem or f"Forgejo has no label named {label!r}"
                ids.append(label_id)
            payload["labels"] = ids
        path = f"repos/{self._repository()}/issues"
        value, problem = self.transport.survey([path, "POST", json.dumps(payload)], cwd=self.root)
        if problem:
            return None, problem
        number = value.get("number") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "Forgejo did not name the issue it opened"
        return number, ""

    def update_issue(self, number: int, title: str, body: str) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/issues/{number}"
        return self._sent(path, "PATCH", {"title": title, "body": body})

    def close_issue(self, number: int) -> tuple[bool, str]:
        path = f"repos/{self._repository()}/issues/{number}"
        return self._sent(path, "PATCH", {"state": "closed"})

    def edit_issue_labels(
        self, number: int, *, add: Sequence[str], remove: Sequence[str]
    ) -> tuple[bool, str]:
        for label in remove:
            done, problem = self.remove_label(number, label)
            if not done:
                return False, problem
        for label in add:
            done, problem = self.add_label(number, label)
            if not done:
                return False, problem
        return True, ""

    def _review_comments(self, number: int) -> tuple[list[dict[str, Any]], str]:
        # A review's comments endpoint takes no page or limit and answers every comment at once,
        # so each review is read with one call: `_pages` would re-read it until its page cap.
        base = f"repos/{self._repository()}/pulls/{number}/reviews"
        reviews, problem = self._pages(base)
        if problem:
            return [], problem
        found: list[dict[str, Any]] = []
        for review in reviews:
            path = f"{base}/{review.get('id')}/comments"
            listing, problem = self.transport.survey([path], cwd=self.root)
            if problem:
                return [], problem
            if not isinstance(listing, list):
                return [], f"Forgejo answered {path} with something other than a list"
            found.extend(item for item in listing if isinstance(item, dict))
        return found, ""

    def review_comment(self, number: int, comment_id: str) -> tuple[dict[str, Any] | None, str]:
        comments, problem = self._review_comments(number)
        if problem:
            return None, problem
        for comment in comments:
            if str(comment.get("id")) == comment_id:
                return ForgejoFacts().review_comment(comment), ""
        return None, f"review comment {comment_id} is not on #{number}"

    def review_thread_page(self, head_ref: str, cursor: str) -> tuple[dict[str, Any], str]:
        # Forgejo answers every thread at once, so `cursor` is ignored.
        pulls, problem = self._pages(f"repos/{self._repository()}/pulls?state=open")
        if problem:
            return {}, problem
        on_head = (
            int(pull["number"]) for pull in pulls if (pull.get("head") or {}).get("ref") == head_ref
        )
        numbers = tuple(sorted(on_head))[:2]
        if not numbers:
            return ForgejoFacts().thread_page((), []), ""
        comments, problem = self._review_comments(numbers[0])
        if problem:
            return {}, problem
        return ForgejoFacts().thread_page(numbers, comments), ""

    def branch_rules(self, name: str, branch: str) -> tuple[dict[str, Any] | None, str]:
        path = f"repos/{self._repository()}/branch_protections/{quote(branch, safe='')}"
        value, problem = self.transport.survey([path], cwd=self.root)
        if self._absent(problem):
            return None, ""
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, "Forgejo answered a branch protection that is not an object"
        return self.rules.document(value, name, branch), ""

    def branch_access(self, branch: str) -> tuple[BranchAccess | None, str]:
        path = f"repos/{self._repository()}/branches/{quote(branch, safe='')}"
        found, problem = self.transport.survey([path], cwd=self.root)
        if problem:
            return (None, "") if self._absent(problem) else (None, problem)
        if not isinstance(found, dict):
            return None, f"Forgejo answered no branch object for {branch}"
        merge, protected = found.get("user_can_merge"), found.get("protected")
        # A protected branch refusing a push says nothing about pushing a new branch, so only a
        # yes is read from `user_can_push`; anything else is unknown.
        push = True if found.get("user_can_push") is True else None
        basis = (
            f"Forgejo: user_can_merge={merge!r}, protected={protected!r}; Forgejo reports no"
            " separate bypass, and user_can_merge already counts any merge whitelist"
        )
        access = BranchAccess(
            branch,
            merge if isinstance(merge, bool) else None,
            protected if isinstance(protected, bool) else None,
            None,
            basis,
            can_push=push,
        )
        return access, ""

    def token_scopes(self) -> tuple[frozenset[str] | None, str]:
        reason = "Forgejo does not report the scopes of the token a call is made with"
        return None, NotSupported(ForgeKind.FORGEJO, "token_scopes", reason).problem

    def create_branch_rules(self, document: dict[str, Any]) -> tuple[bool, str]:
        payload, problem = self.rules.protection(document)
        if payload is None:
            return False, problem
        path = f"repos/{self._repository()}/branch_protections"
        self._declare_waivers(document)
        return self._sent(path, "POST", {**payload, "rule_name": self.rules.branch(document)})

    def update_branch_rules(self, rules_id: str, document: dict[str, Any]) -> tuple[bool, str]:
        payload, problem = self.rules.protection(document)
        if payload is None:
            return False, problem
        path = f"repos/{self._repository()}/branch_protections/{quote(rules_id, safe='')}"
        self._declare_waivers(document)
        return self._sent(path, "PATCH", payload)

    def _declare_waivers(self, document: dict[str, Any]) -> None:
        """Every waived rule, on stderr before the write, in every run's log."""
        for line in self.rules.waivers(document):
            print(line, file=sys.stderr)
