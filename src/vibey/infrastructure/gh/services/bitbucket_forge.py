# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Bitbucket Cloud forge adapter: the forge-neutral verbs, spoken as REST 2.0 API calls (#298).

Implements `vibey.infrastructure.gh.services.interfaces.forge_adapter_interface` on the `BitbucketTransport`. The
repository is `workspace/slug`, and every path below is relative to `/2.0/`.

Bitbucket Cloud has no equivalent for a few verbs, and each of them answers with a
`NotSupported` problem that names the verb and the reason rather than an empty value, because
a forge that cannot be asked must never read as a forge that answered "nothing":

- **releases and labels.** Bitbucket has neither object. A tag is the nearest thing to a release.
- **an administrator merge.** Bitbucket has no way to merge past a failing branch restriction.

The transport follows a listing's `next` links to the end, so a verb that is asked for `limit`
rows takes the first `limit` of what came back; it never reports a truncated list as whole.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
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
from vibey.infrastructure.gh.services.bitbucket_transport import BitbucketTransport
from vibey.infrastructure.gh.services.interfaces.bitbucket_forge_interface import (
    BitbucketForgeInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.not_supported import NotSupported


@dataclass(frozen=True)
class BitbucketForge(BitbucketForgeInterface, ForgeAdapterInterface):
    """One Bitbucket Cloud repository, reached through `BitbucketTransport`."""

    MERGE_STRATEGIES = {"squash": "squash", "merge": "merge_commit", "rebase": "fast_forward"}

    CHECK_CONCLUSIONS = {"SUCCESSFUL": "success", "FAILED": "failure", "STOPPED": "cancelled"}

    REWRITE_KINDS = ("force", "delete")

    ALL_PULL_REQUEST_STATES = "&".join(
        f"state={state}" for state in ("OPEN", "MERGED", "DECLINED", "SUPERSEDED")
    )

    _NO_OBJECT = {
        "release": "Bitbucket has no release object; a tag is the nearest thing",
        "label": "Bitbucket has no labels on issues or pull requests",
    }

    _NO_FACTS = "no Bitbucket translator for the change-request facts exists yet"

    _NO_LISTING = "no Bitbucket reader for filtered pull request listings exists yet"

    _NO_SECRET_LIST = "no verified Bitbucket route for listing repository secrets exists yet"

    _NO_ISSUE_READS = "no Bitbucket reader for issues exists yet"

    _NO_ISSUES = "no verified Bitbucket route for issue comments exists yet"

    _NO_ACTIONS = "no verified Bitbucket route for this pull request action exists yet"

    _NO_CHECK_WAIT = "no Bitbucket poller for a pull request's build statuses exists yet"

    _NO_PULL_REQUEST_READS = (
        "no Bitbucket reader for a pull request's comments or diffstat exists yet"
    )

    root: WorkingDirectory
    repository: str = ""
    transport: ForgeTransportInterface = field(default_factory=BitbucketTransport)

    def for_repository(self, repository: str) -> BitbucketForge:
        return replace(self, repository=repository)

    def list_artifacts(
        self,
        forge_class: str,
        since: str | None = None,
        page: int = 1,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], str]:
        if forge_class in ("release", "label"):
            return [], self._unsupported(
                f"{forge_class} listing", BitbucketForge._NO_OBJECT[forge_class]
            )
        paths = {
            "issue": f"{self._base()}/issues",
            "change-request": f"{self._base()}/pullrequests?{BitbucketForge.ALL_PULL_REQUEST_STATES}",
        }
        path = paths.get(forge_class)
        if path is None:
            return [], f"Bitbucket adapter does not support artifact class {forge_class!r}"
        query = f"page={page}&pagelen={limit}"
        if since:
            query += "&q=" + quote(f'updated_on>"{since}"', safe="")
        value, problem = self.transport.survey(
            [path + ("&" if "?" in path else "?") + query], cwd=self.root
        )
        if problem:
            return [], problem
        if not isinstance(value, list):
            return [], "Expected list of artifacts"
        return [item for item in value if isinstance(item, dict)][:limit], ""

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        pulls, problem = self.transport.survey(
            [f"{self._base()}/pullrequests?state=OPEN&pagelen={limit}"], cwd=self.root
        )
        if problem:
            return frozenset(), problem
        if not isinstance(pulls, list):
            return frozenset(), "Expected list of pull requests"
        heads = (
            BitbucketForge._name(pull.get("source"), "branch", "name")
            for pull in pulls[:limit]
            if isinstance(pull, dict)
        )
        return frozenset(head for head in heads if head), ""

    def delivery_issues(self, *, limit: int) -> tuple[tuple[IssueObservation, ...], str]:
        reason = "its issues carry no labels, so the forecast cannot size them"
        return (), self._unsupported("delivery issue history", reason)

    def delivery_change_requests(
        self, *, limit: int
    ) -> tuple[tuple[PullRequestObservation, ...], str]:
        reason = "its pull request listing states no merge time"
        return (), self._unsupported("delivery pull request history", reason)

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        return (), self._unsupported("releases", BitbucketForge._NO_OBJECT["release"])

    def get_change_request(self, number: int) -> tuple[ChangeRequest | None, str]:
        value, problem = self.transport.survey(
            [f"{self._base()}/pullrequests/{number}"], cwd=self.root
        )
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, f"Expected object for PR {number}"
        source = value.get("source")
        destination = value.get("destination")
        return (
            ChangeRequest(
                number=int(value.get("id", 0)),
                head_ref=BitbucketForge._name(source, "branch", "name"),
                head_sha=BitbucketForge._name(source, "commit", "hash"),
                base_ref=BitbucketForge._name(destination, "branch", "name"),
                title=str(value.get("title", "")),
                body=str(value.get("description", "")),
                state=str(value.get("state", "")),
            ),
            "",
        )

    def get_issue(self, number: int) -> tuple[ForgeIssue | None, str]:
        value, problem = self.transport.survey([f"{self._base()}/issues/{number}"], cwd=self.root)
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, f"Expected object for issue {number}"
        return (
            ForgeIssue(
                number=int(value.get("id", 0)),
                title=str(value.get("title", "")),
                body=BitbucketForge._name(value, "content", "raw"),
                state=str(value.get("state", "")),
            ),
            "",
        )

    def get_issue_thread(self, number: int) -> tuple[tuple[ForgeComment, ...], str]:
        value, problem = self.transport.survey(
            [f"{self._base()}/issues/{number}/comments"], cwd=self.root
        )
        if problem:
            value, problem = self.transport.survey(
                [f"{self._base()}/pullrequests/{number}/comments"], cwd=self.root
            )
        if problem:
            return (), problem
        if not isinstance(value, list):
            return (), "Comments field is not a list"
        return tuple(BitbucketForge._comment(row) for row in value if isinstance(row, dict)), ""

    def get_reviews(self, number: int) -> tuple[tuple[ForgeReview, ...], str]:
        value, problem = self.transport.survey(
            [f"{self._base()}/pullrequests/{number}"], cwd=self.root
        )
        if problem:
            return (), problem
        if not isinstance(value, dict):
            return (), f"Expected object for PR {number}"
        participants = value.get("participants", [])
        if not isinstance(participants, list):
            return (), "Participants field is not a list"
        reviews = []
        for row in participants:
            if not isinstance(row, dict) or row.get("role") != "REVIEWER":
                continue
            verdict = BitbucketForge._verdict(row)
            if verdict:
                user = row.get("user")
                reviews.append(
                    ForgeReview(
                        id=BitbucketForge._name(user, "account_id")
                        or BitbucketForge._name(user, "uuid"),
                        author=BitbucketForge._author(user),
                        verdict=verdict,
                    )
                )
        return tuple(reviews), ""

    def get_check_results(self, head_sha: str) -> tuple[tuple[CheckResult, ...], str]:
        value, problem = self.transport.survey(
            [f"{self._base()}/commit/{quote(head_sha, safe='')}/statuses"], cwd=self.root
        )
        if problem:
            return (), problem
        if not isinstance(value, list):
            return (), "Check results are not a list"
        return (
            tuple(
                CheckResult(
                    str(row.get("name") or row.get("key", "")),
                    head_sha,
                    BitbucketForge.CHECK_CONCLUSIONS.get(str(row.get("state", "")), ""),
                )
                for row in value
                if isinstance(row, dict)
            ),
            "",
        )

    def change_request_facts(
        self, number: int, *, fields: Sequence[str] = ()
    ) -> tuple[dict[str, Any] | None, str]:
        return None, self._unsupported("change request facts", BitbucketForge._NO_FACTS)

    def change_request_with_thread(self, number: int) -> tuple[dict[str, Any] | None, str]:
        return None, self._unsupported(
            "change request facts with the conversation", BitbucketForge._NO_FACTS
        )

    def change_request_text(self, number: int) -> tuple[tuple[str, str] | None, str]:
        change, problem = self.get_change_request(number)
        if change is None:
            return None, problem
        return (change.title, change.body), ""

    def change_request_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        return (), self._unsupported(
            "change request comment bodies", BitbucketForge._NO_PULL_REQUEST_READS
        )

    def changed_paths(self, number: int) -> tuple[tuple[tuple[str, ...], int] | None, str]:
        return None, self._unsupported("changed paths", BitbucketForge._NO_PULL_REQUEST_READS)

    def open_change_request_numbers(self, *, base: str) -> tuple[tuple[int, ...], str]:
        return (), self._unsupported("listing open change requests", BitbucketForge._NO_LISTING)

    def open_change_request_between(self, *, base: str, head: str) -> tuple[int | None, str]:
        return None, self._unsupported(
            "finding the open change request between branches", BitbucketForge._NO_LISTING
        )

    def labelled_open_change_request_numbers(self, *, label: str) -> tuple[tuple[int, ...], str]:
        return (), self._unsupported("listing labelled change requests", BitbucketForge._NO_LISTING)

    def open_change_request_branches(self, *, limit: int) -> tuple[tuple[ChangeRequest, ...], str]:
        return (), self._unsupported(
            "listing open change request branches", BitbucketForge._NO_LISTING
        )

    def wait_for_checks(
        self, number: int, *, interval_seconds: int, timeout_seconds: int
    ) -> tuple[bool, str]:
        return False, self._unsupported("waiting for checks", BitbucketForge._NO_CHECK_WAIT)

    def comment_on_change_request(self, number: int, body: str) -> tuple[bool, str]:
        payload = json.dumps({"content": {"raw": body}})
        _, problem = self.transport.survey(
            [f"{self._base()}/pullrequests/{number}/comments", "POST", payload], cwd=self.root
        )
        return (False, problem) if problem else (True, "")

    def mark_ready(self, number: int) -> tuple[bool, str]:
        return False, self._unsupported("marking a pull request ready", BitbucketForge._NO_ACTIONS)

    def close_change_request(self, number: int) -> tuple[bool, str]:
        return False, self._unsupported("closing a pull request", BitbucketForge._NO_ACTIONS)

    def update_change_request_branch(self, number: int) -> tuple[bool, str]:
        return False, self._unsupported(
            "updating a pull request's branch", BitbucketForge._NO_ACTIONS
        )

    def fork_clone_url(self, owner: str, name: str) -> tuple[str, str]:
        return "", self._unsupported("naming a fork's clone URL", BitbucketForge._NO_ACTIONS)

    def create_change_request(
        self, *, base: str, head: str, title: str, body: str, draft: bool = False
    ) -> tuple[int | None, str]:
        payload: dict[str, Any] = {
            "title": title,
            "description": body,
            "source": {"branch": {"name": head}},
            "destination": {"branch": {"name": base}},
        }
        if draft:
            payload["draft"] = True
        value, problem = self.transport.survey(
            [f"{self._base()}/pullrequests", "POST", json.dumps(payload)], cwd=self.root
        )
        if problem:
            return None, problem
        number = value.get("id") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "Bitbucket opened a pull request but did not answer its number"
        return number, ""

    def update_change_request(self, number: int, *, title: str, body: str) -> tuple[bool, str]:
        payload = {"title": title, "description": body}
        _, problem = self.transport.survey(
            [f"{self._base()}/pullrequests/{number}", "PUT", json.dumps(payload)], cwd=self.root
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
        if bypass_rules:
            return False, self._unsupported(
                "an administrator merge", "Bitbucket cannot merge past a failing branch restriction"
            )
        strategy = BitbucketForge.MERGE_STRATEGIES.get(method)
        if strategy is None:
            return False, f"Bitbucket has no merge method {method!r}"
        payload: dict[str, Any] = {"merge_strategy": strategy}
        if commit_body is not None:
            payload["message"] = commit_body
        _, problem = self.transport.survey(
            [f"{self._base()}/pullrequests/{number}/merge", "POST", json.dumps(payload)],
            cwd=self.root,
        )
        return (False, problem) if problem else (True, "")

    def add_label(self, number: int, label: str) -> tuple[bool, str]:
        return False, self._unsupported("adding a label", BitbucketForge._NO_OBJECT["label"])

    def remove_label(self, number: int, label: str) -> tuple[bool, str]:
        return False, self._unsupported("removing a label", BitbucketForge._NO_OBJECT["label"])

    def create_label(
        self, name: str, *, colour: str, description: str, update_existing: bool
    ) -> tuple[bool, str]:
        return False, self._unsupported("creating a label", BitbucketForge._NO_OBJECT["label"])

    def issue_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        return None, self._unsupported("issue facts", BitbucketForge._NO_ISSUE_READS)

    def subject_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        return None, self._unsupported("subject facts", BitbucketForge._NO_ISSUE_READS)

    def open_issues(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        return (), self._unsupported("open issues", BitbucketForge._NO_ISSUE_READS)

    def review_comment(self, number: int, comment_id: str) -> tuple[dict[str, Any] | None, str]:
        return None, self._unsupported("a review comment", BitbucketForge._NO_ISSUE_READS)

    def review_thread_page(self, head_ref: str, cursor: str) -> tuple[dict[str, Any], str]:
        return {}, self._unsupported("review threads", BitbucketForge._NO_ISSUE_READS)

    def comment_on_issue(self, number: int, body: str) -> tuple[bool, str]:
        return False, self._unsupported("commenting on an issue", BitbucketForge._NO_ISSUES)

    def create_issue_comment(self, number: int, body: str) -> tuple[str, str]:
        return "", self._unsupported("commenting on an issue", BitbucketForge._NO_ISSUES)

    def update_comment(self, comment: Mapping[str, Any], body: str) -> tuple[bool, str]:
        return False, self._unsupported("editing a comment", BitbucketForge._NO_ISSUES)

    def open_issue_bodies(self) -> tuple[tuple[dict[str, Any], ...], str]:
        return (), self._unsupported("listing issues", BitbucketForge._NO_ISSUES)

    def open_issue_summaries(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        return (), self._unsupported("listing issues", BitbucketForge._NO_ISSUES)

    def issue_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        return (), self._unsupported("reading an issue's comments", BitbucketForge._NO_ISSUES)

    def create_issue(self, title: str, body: str, labels: Sequence[str]) -> tuple[int | None, str]:
        return None, self._unsupported("opening an issue", BitbucketForge._NO_ISSUES)

    def update_issue(self, number: int, title: str, body: str) -> tuple[bool, str]:
        return False, self._unsupported("editing an issue", BitbucketForge._NO_ISSUES)

    def close_issue(self, number: int) -> tuple[bool, str]:
        return False, self._unsupported("closing an issue", BitbucketForge._NO_ISSUES)

    def edit_issue_labels(
        self, number: int, *, add: Sequence[str], remove: Sequence[str]
    ) -> tuple[bool, str]:
        return False, self._unsupported("labelling an issue", BitbucketForge._NO_ISSUES)

    def secret_names(self) -> tuple[frozenset[str], str]:
        return frozenset(), self._unsupported("listing secrets", BitbucketForge._NO_SECRET_LIST)

    def tag_target(self, tag: str) -> tuple[str | None, str]:
        return None, self._unsupported("reading a tag", BitbucketForge._NO_OBJECT["release"])

    def create_tag(self, tag: str, sha: str) -> tuple[bool, str]:
        return False, self._unsupported("creating a tag", BitbucketForge._NO_OBJECT["release"])

    def release_by_tag(self, tag: str) -> tuple[ForgeRelease | None, str]:
        return None, self._unsupported("reading a release", BitbucketForge._NO_OBJECT["release"])

    def create_release(
        self, tag: str, *, target: str, title: str, generate_notes: bool
    ) -> tuple[ForgeRelease | None, str]:
        return None, self._unsupported("creating a release", BitbucketForge._NO_OBJECT["release"])

    def set_protected_ref(self, ref: str, protected: bool) -> tuple[bool, str]:
        if protected:
            for kind in BitbucketForge.REWRITE_KINDS:
                payload = json.dumps({"kind": kind, "branch_match_kind": "glob", "pattern": ref})
                _, problem = self.transport.survey(
                    [f"{self._base()}/branch-restrictions", "POST", payload], cwd=self.root
                )
                if problem:
                    return False, problem
            return True, ""
        rows, problem = self.transport.survey(
            [f"{self._base()}/branch-restrictions"], cwd=self.root
        )
        if problem:
            return False, problem
        if not isinstance(rows, list):
            return False, "Expected list of branch restrictions"
        for row in rows:
            if (
                isinstance(row, dict)
                and row.get("pattern") == ref
                and row.get("kind") in BitbucketForge.REWRITE_KINDS
            ):
                _, problem = self.transport.survey(
                    [f"{self._base()}/branch-restrictions/{row.get('id')}", "DELETE", ""],
                    cwd=self.root,
                )
                if problem:
                    return False, problem
        return True, ""

    def get_protected_refs(self) -> tuple[frozenset[str], str]:
        rows, problem = self.transport.survey(
            [f"{self._base()}/branch-restrictions"], cwd=self.root
        )
        if problem:
            return frozenset(), problem
        if not isinstance(rows, list):
            return frozenset(), "Expected list of branch restrictions"
        return (
            frozenset(
                str(row["pattern"])
                for row in rows
                if isinstance(row, dict)
                and row.get("kind") in BitbucketForge.REWRITE_KINDS
                and row.get("pattern")
            ),
            "",
        )

    def repository_name(self) -> tuple[str, str]:
        if self.repository:
            return self.repository, ""
        remedy = "set [platform] repository, or give the clone an origin remote"
        return "", f"no Bitbucket repository is named: {remedy}"

    def delete_branch(self, branch: str) -> tuple[bool, str]:
        branch_path = quote(branch, safe="/")
        path = f"{self._base()}/refs/branches/{branch_path}"
        _, problem = self.transport.survey([path, "DELETE", ""], cwd=self.root)
        if problem:
            return False, problem
        return True, ""

    def _base(self) -> str:
        return f"repositories/{quote(self.repository, safe='/')}"

    @staticmethod
    def _unsupported(verb: str, reason: str) -> str:
        return NotSupported(ForgeKind.BITBUCKET, verb, reason).problem

    @staticmethod
    def _name(node: object, *path: str) -> str:
        """Walk `path` through nested objects; anything missing or not an object reads as empty."""
        for key in path:
            if not isinstance(node, dict):
                return ""
            node = node.get(key)
        return node if isinstance(node, str) else ""

    @staticmethod
    def _author(user: object) -> str:
        return BitbucketForge._name(user, "nickname") or BitbucketForge._name(user, "display_name")

    @staticmethod
    def _comment(row: dict[str, Any]) -> ForgeComment:
        return ForgeComment(
            id=str(row.get("id", "")),
            author=BitbucketForge._author(row.get("user")),
            body=BitbucketForge._name(row, "content", "raw"),
        )

    @staticmethod
    def _verdict(participant: dict[str, Any]) -> str:
        """A reviewer's neutral verdict, or empty while they have not given one."""
        if participant.get("state") == "changes_requested":
            return "CHANGES_REQUESTED"
        if participant.get("approved") is True or participant.get("state") == "approved":
            return "APPROVED"
        return ""

    def branch_rules(self, name: str, branch: str) -> tuple[dict[str, Any] | None, str]:
        return None, self._no_branch_rules()

    def branch_access(self, branch: str) -> tuple[BranchAccess | None, str]:
        reason = (
            "Bitbucket states branch restrictions, not whether this identity "
            "may merge into a branch"
        )
        return None, NotSupported(ForgeKind.BITBUCKET, "branch_access", reason).problem

    def token_scopes(self) -> tuple[frozenset[str] | None, str]:
        reason = "vibey-gh reads no scope list from a Bitbucket token"
        return None, NotSupported(ForgeKind.BITBUCKET, "token_scopes", reason).problem

    def create_branch_rules(self, document: dict[str, Any]) -> tuple[bool, str]:
        return False, self._no_branch_rules()

    def update_branch_rules(self, rules_id: str, document: dict[str, Any]) -> tuple[bool, str]:
        return False, self._no_branch_rules()

    @staticmethod
    def _no_branch_rules() -> str:
        reason = (
            "Bitbucket expresses protection as branch restrictions, "
            "which vibey-gh does not map rulesets onto"
        )
        return NotSupported(ForgeKind.BITBUCKET, "branch rules", reason).problem
