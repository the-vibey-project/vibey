# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The GitHub forge adapter: the forge-neutral verbs, spoken as `gh` command lines.

Implements `vibey.infrastructure.gh.services.interfaces.forge_adapter_interface` on the `gh` transport. Every
command line here is one that already ran before the adapter existed, moved rather than
rewritten, with the same argv and the same working directory: the adapter's job is to
translate the answer into `vibey.infrastructure.gh.models.forge` nouns, not to ask a different question. The
proof is in `test/test_forge_github.py`, which drives the code as it stood and the code as
it stands through one fake `gh` and requires the same invocations and the same report.

`gh` runs in the repository's clone, as it always has, so it finds the repository from
the clone's own remote rather than from anything this process tells it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any
from urllib.parse import quote, urlencode, urlparse

from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.branch_access import BranchAccess
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.forge_comment import ForgeComment
from vibey.infrastructure.gh.models.forge_issue import ForgeIssue
from vibey.infrastructure.gh.models.forge_release import ForgeRelease
from vibey.infrastructure.gh.models.forge_review import ForgeReview
from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation
from vibey.infrastructure.gh.services.delivery_sources import DeliverySources
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import (
    GhTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_forge_interface import GitHubForgeInterface
from vibey.infrastructure.gh.services.paginated_json import PaginatedJson
from vibey.infrastructure.gh.services.protected_paths_guard import ProtectedPathsGuard


@dataclass(frozen=True)
class GitHubForge(GitHubForgeInterface, ForgeAdapterInterface):
    """One GitHub repository, reached through `gh` run in its clone at `root`."""

    GH_DEFAULT_HOST = "github.com"
    # `current_user_can_bypass` values that let this identity past a ruleset.
    BYPASSING = frozenset({"always", "pull_requests_only", "exempt"})

    UPDATE_COMMENT_MUTATION = (
        "mutation($id:ID!,$body:String!){updateIssueComment(input:{id:$id,body:$body})"
        "{issueComment{id}}}"
    )

    _PROJECTS_CLASSIC = re.compile(r"projects \(classic\)|projectcards", re.IGNORECASE)

    _CHANGE_REQUEST_FACT_FIELD_NAMES = (
        "number",
        "title",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "headRefOid",
        "headRefName",
        "baseRefName",
        "isCrossRepository",
        "body",
        "changedFiles",
    )

    REVIEW_THREADS_PER_PAGE = 100

    REVIEW_THREADS_QUERY = """
query($owner:String!,$name:String!,$branch:String!,$after:String){
  repository(owner:$owner,name:$name){
    pullRequests(headRefName:$branch,states:OPEN,first:2){
      nodes{
        number
        reviewThreads(first:PER_PAGE,after:$after){
          pageInfo{hasNextPage endCursor}
          nodes{
            isResolved
            comments(first:1){nodes{path line originalLine body author{login}}}
          }
        }
      }
    }
  }
}
""".replace("PER_PAGE", str(REVIEW_THREADS_PER_PAGE))

    ISSUE_FACT_FIELDS = "number,title,body,state,author,labels,comments,createdAt,url"

    SUMMARY_FIELDS = "number,title,body,labels,createdAt"

    SUBJECT_FACT_FIELDS = "number,title,body,state,author,labels,comments,url"

    CHANGE_REQUEST_FACT_FIELDS = ",".join(_CHANGE_REQUEST_FACT_FIELD_NAMES)

    _THREADED_CHANGE_REQUEST_FIELD_NAMES = (
        "number",
        "title",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "comments",
        "headRefOid",
        "headRefName",
        "headRepository",
        "headRepositoryOwner",
        "isCrossRepository",
        "baseRefName",
        "body",
    )

    THREADED_CHANGE_REQUEST_FIELDS = ",".join(_THREADED_CHANGE_REQUEST_FIELD_NAMES)

    root: WorkingDirectory
    repository: str = ""
    transport: GhTransportInterface = field(default_factory=GhTransport)
    # GitHub pages check runs, 30 at a time unless asked. Both limits are the adopter's (12.c).
    check_page_size: int = 100
    check_max_pages: int = 50

    def for_repository(self, repository: str) -> GitHubForge:
        return replace(self, repository=repository)

    def list_artifacts(
        self,
        forge_class: str,
        since: str | None = None,
        page: int = 1,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], str]:
        name, problem = self.repository_name()
        if problem:
            return [], problem
        # Map neutral class name to gh endpoint
        mapping = {
            "issue": f"repos/{name}/issues?state=all&sort=updated&direction=asc",
            "comment": f"repos/{name}/issues/comments?sort=updated&direction=asc",
            "change-request": f"repos/{name}/pulls?state=all&sort=updated&direction=desc",
            "review-comment": f"repos/{name}/pulls/comments?sort=updated&direction=asc",
            "label": f"repos/{name}/labels",
            "milestone": f"repos/{name}/milestones?state=all",
            "release": f"repos/{name}/releases",
            "tag": f"repos/{name}/tags",
        }
        path = mapping.get(forge_class)
        if not path:
            return [], f"GitHub adapter does not support artifact class {forge_class!r}"

        query = {"page": str(page), "per_page": str(limit)}
        if since and forge_class in {"issue", "comment", "review-comment"}:
            query["since"] = since
        separator = "&" if "?" in path else "?"
        val, problem = self.transport.survey(
            ["api", path + separator + urlencode(query)], cwd=self.root
        )
        if problem:
            return [], problem
        if not isinstance(val, list):
            return [], "Expected list of artifacts"
        return [item for item in val if isinstance(item, dict)], ""

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        pulls, problem = self._listing("pr", "list", "--json", "headRefName", "--limit", str(limit))
        heads = frozenset(
            head
            for pull in pulls
            if isinstance(pull, dict) and isinstance(head := pull.get("headRefName", ""), str)
        )
        return heads, problem

    def delivery_issues(self, *, limit: int) -> tuple[tuple[IssueObservation, ...], str]:
        rows, problem = self._delivery_rows("issue", DeliverySources._ISSUE_FIELDS, limit)
        return DeliverySources.issues(rows), problem

    def delivery_change_requests(
        self, *, limit: int
    ) -> tuple[tuple[PullRequestObservation, ...], str]:
        rows, problem = self._delivery_rows("pr", DeliverySources._PR_FIELDS, limit)
        return DeliverySources.pull_requests(rows), problem

    def _delivery_rows(self, noun: str, fields: str, limit: int) -> tuple[list[Any], str]:
        name, problem = self.repository_name()
        if problem:
            return [], problem
        argv = [noun, "list", "--repo", name, "--state", "all", "--limit", str(limit)]
        value, problem = self.transport.survey([*argv, "--json", fields], cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(value, list):
            return [], f"`gh {noun} list` answered with something other than a list"
        return value, ""

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        rows, problem = self._listing(
            "release", "list", "--json", "tagName,name,isDraft", "--limit", str(limit)
        )
        releases = tuple(
            ForgeRelease(
                tag=str(row.get("tagName") or ""),
                name=str(row.get("name") or ""),
                draft=bool(row.get("isDraft")),
            )
            for row in rows
            if isinstance(row, dict)
        )
        return releases, problem

    def get_change_request(self, number: int) -> tuple[ChangeRequest | None, str]:
        val, problem = self.transport.survey(
            [
                "pr",
                "view",
                str(number),
                "--json",
                "number,headRefName,headRefOid,baseRefName,title,body,state",
            ],
            cwd=self.root,
        )
        if problem:
            return None, problem
        if not isinstance(val, dict):
            return None, f"Expected object for PR {number}"
        return (
            ChangeRequest(
                number=int(val.get("number", 0)),
                head_ref=str(val.get("headRefName", "")),
                head_sha=str(val.get("headRefOid", "")),
                base_ref=str(val.get("baseRefName", "")),
                title=str(val.get("title", "")),
                body=str(val.get("body", "")),
                state=str(val.get("state", "")),
            ),
            "",
        )

    def get_issue(self, number: int) -> tuple[ForgeIssue | None, str]:
        val, problem = self.transport.survey(
            ["issue", "view", str(number), "--json", "number,title,body,state"], cwd=self.root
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
        val, problem = self.transport.survey(
            ["issue", "view", str(number), "--json", "comments"], cwd=self.root
        )
        if problem:
            return (), problem
        if not isinstance(val, dict):
            return (), f"Expected object for issue {number}"
        comments = val.get("comments", [])
        if not isinstance(comments, list):
            return (), "Comments field is not a list"
        return (
            tuple(
                ForgeComment(
                    id=str(c.get("id", "")),
                    author=str(c.get("author", "")),
                    body=str(c.get("body", "")),
                )
                for c in comments
                if isinstance(c, dict)
            ),
            "",
        )

    def get_reviews(self, number: int) -> tuple[tuple[ForgeReview, ...], str]:
        name, problem = self.repository_name()
        if problem:
            return (), problem
        val, problem = self.transport.survey(
            ["api", f"repos/{name}/pulls/{number}/reviews"], cwd=self.root
        )
        if problem:
            return (), problem
        if not isinstance(val, list):
            return (), "Expected list of reviews"
        return (
            tuple(
                ForgeReview(
                    id=str(r.get("id", "")),
                    author=str(r.get("user", {}).get("login", "")),
                    verdict=str(r.get("state", "")),
                    body=str(r.get("body", "")),
                )
                for r in val
                if isinstance(r, dict)
            ),
            "",
        )

    def get_check_results(self, head_sha: str) -> tuple[tuple[CheckResult, ...], str]:
        name, problem = self.repository_name()
        if problem:
            return (), problem
        runs, problem = self._check_runs(name, head_sha)
        if problem:
            return (), problem
        results: list[CheckResult] = []
        for entry in runs:
            if not isinstance(entry, dict):
                continue
            finished = entry.get("status") == "completed"
            conclusion = str(entry.get("conclusion") or "") if finished else ""
            results.append(CheckResult(str(entry.get("name") or ""), head_sha, conclusion))
        return tuple(results), ""

    def _check_runs(self, repository: str, head_sha: str) -> tuple[list[Any], str]:
        """Every page of the commit's check runs, or a problem: never part of them.

        A gate read off a partial list is a verdict wider than its evidence (10.f), so a
        listing that does not end inside `check_max_pages` is refused.
        """
        route = f"repos/{repository}/commits/{head_sha}/check-runs"
        runs: list[Any] = []
        for page in range(1, self.check_max_pages + 1):
            query = f"per_page={self.check_page_size}&page={page}"
            val, problem = self._read(["api", f"{route}?{query}"])
            if problem:
                return [], problem
            if not isinstance(val, dict):
                return [], "Expected object for check-runs"
            found = val.get("check_runs", [])
            if not isinstance(found, list):
                return [], "check_runs field is not a list"
            runs.extend(found)
            total = val.get("total_count")
            if len(found) < self.check_page_size or (isinstance(total, int) and len(runs) >= total):
                return runs, ""
        return [], (
            f"check-runs for {head_sha} exceed {self.check_max_pages} pages of "
            f"{self.check_page_size}; refusing a partial gate read"
        )

    def secret_names(self) -> tuple[frozenset[str], str]:
        value, problem = self._read(self._scoped(["secret", "list"], ["--json", "name"]))
        if problem:
            return frozenset(), problem
        if not isinstance(value, list):
            return frozenset(), "`gh secret list` returned JSON that is not a list"
        names = (item.get("name") for item in value if isinstance(item, dict))
        return frozenset(name for name in names if isinstance(name, str)), ""

    def tag_target(self, tag: str) -> tuple[str | None, str]:
        name, problem = self.repository_name()
        if problem:
            return None, problem
        run, problem = self._run(["api", f"repos/{name}/git/ref/tags/{tag}"])
        if run is None:
            return None, problem
        if run.returncode:
            if "(HTTP 404)" in (run.stderr or ""):
                return None, ""
            return None, self._failed(run, "gh api")
        unreadable = "`gh api` returned a tag reference that could not be read"
        try:
            data = json.loads(run.stdout)
        except ValueError:
            return None, unreadable
        sha = (data.get("object") or {}).get("sha") if isinstance(data, dict) else None
        if not isinstance(sha, str):
            return None, unreadable
        return sha, ""

    def create_tag(self, tag: str, sha: str) -> tuple[bool, str]:
        name, problem = self.repository_name()
        if problem:
            return False, problem
        args = ["api", f"repos/{name}/git/refs", "--method", "POST"]
        args += ["--field", f"ref=refs/tags/{tag}", "--field", f"sha={sha}"]
        run, problem = self._run(args)
        if run is None:
            return False, problem
        if run.returncode:
            return False, self._failed(run, "gh api")
        return True, ""

    def release_by_tag(self, tag: str) -> tuple[ForgeRelease | None, str]:
        run, problem = self._run(self._scoped(["release", "view", tag], []))
        if run is None:
            return None, problem
        if run.returncode == 0:
            return ForgeRelease(tag=tag), ""
        if "release not found" in (run.stderr or "").lower():
            return None, ""
        return None, self._failed(run, "gh release view")

    def create_release(
        self, tag: str, *, target: str, title: str, generate_notes: bool
    ) -> tuple[ForgeRelease | None, str]:
        args = self._scoped(["release", "create", tag], ["--target", target, "--title", title])
        if generate_notes:
            args.append("--generate-notes")
        run, problem = self._run(args)
        if run is None:
            return None, problem
        if run.returncode:
            return None, self._failed(run, "gh release create")
        return ForgeRelease(tag=tag, name=title), ""

    def set_protected_ref(self, ref: str, protected: bool) -> tuple[bool, str]:
        name, problem = self.repository_name()
        if problem:
            return False, problem
        method = "PUT" if protected else "DELETE"
        _, problem = self.transport.survey(
            ["api", f"repos/{name}/branches/{ref}/protection", "--method", method],
            cwd=self.root,
        )
        if problem:
            return False, problem
        return True, ""

    def get_protected_refs(self) -> tuple[frozenset[str], str]:
        name, problem = self.repository_name()
        if problem:
            return frozenset(), problem
        val, problem = self.transport.survey(["api", f"repos/{name}/branches"], cwd=self.root)
        if problem:
            return frozenset(), problem
        if not isinstance(val, list):
            return frozenset(), "Expected list of branches"
        protected = {
            str(b.get("name", "")) for b in val if isinstance(b, dict) and b.get("protected", False)
        }
        return frozenset(protected), ""

    def _listing(self, *args: str) -> tuple[list[Any], str]:
        value, problem = self.transport.survey(args, cwd=self.root)
        if problem:
            return [], problem
        if not isinstance(value, list):
            label = " ".join((self.transport.executable, *args[:2]))
            return [], f"`{label}` returned a JSON object where a listing was expected"
        return value, ""

    def repository_name(self) -> tuple[str, str]:
        if self.repository:
            return self.repository, ""
        exported = os.environ.get("GH_REPO", "")
        if exported:
            return exported, ""
        value, problem = self._read(["repo", "view", "--json", "nameWithOwner"])
        if problem:
            return "", problem
        name = value.get("nameWithOwner") if isinstance(value, dict) else None
        if isinstance(name, str) and name:
            return name, ""
        return "", "`gh repo view` did not name the repository"

    def delete_branch(self, branch: str) -> tuple[bool, str]:
        name, problem = self.repository_name()
        if problem:
            return False, problem
        run, problem = self._run(
            ["api", f"repos/{name}/git/refs/heads/{branch}", "--method", "DELETE"]
        )
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        return False, self._failed(run, "gh api", with_stdout=True)

    def _scoped(self, head: list[str], tail: list[str]) -> list[str]:
        """`head`, then `--repo <name>` only when this adapter is bound, then `tail`."""
        return head + (["--repo", self.repository] if self.repository else []) + tail

    def _read(self, args: Sequence[str], *, stdin: str | None = None) -> tuple[Any, str]:
        """The JSON `gh` printed, and a problem. Never raises (vibey-gh ADR 0001)."""
        try:
            return self.transport.json(args, cwd=self.root, stdin=stdin), ""
        except FileNotFoundError:
            return None, self._not_installed()
        except RuntimeError as error:
            return None, str(error)
        except ValueError:
            label = " ".join((self.transport.executable, *args[:2]))
            return None, f"`{label}` returned output that is not JSON"

    def _run(
        self, args: Sequence[str], *, stdin: str | None = None
    ) -> tuple[subprocess.CompletedProcess[str] | None, str]:
        """The finished `gh` process, whatever it exited with, and a problem."""
        try:
            return self.transport.run(args, cwd=self.root, stdin=stdin), ""
        except FileNotFoundError:
            return None, self._not_installed()

    def _not_installed(self) -> str:
        return f"the GitHub CLI (`{self.transport.executable}`) is not installed"

    @staticmethod
    def _failed(
        run: subprocess.CompletedProcess[str], label: str, *, with_stdout: bool = False
    ) -> str:
        """What a failed `gh` said, or which command exited with what."""
        detail = (run.stderr or (run.stdout if with_stdout else "") or "").strip()
        return detail or f"`{label}` exited {run.returncode}"

    def change_request_facts(
        self, number: int, *, fields: Sequence[str] = ()
    ) -> tuple[dict[str, Any] | None, str]:
        return self._change_request(
            number, ",".join(fields) or GitHubForge.CHANGE_REQUEST_FACT_FIELDS
        )

    def change_request_with_thread(self, number: int) -> tuple[dict[str, Any] | None, str]:
        return self._change_request(number, GitHubForge.THREADED_CHANGE_REQUEST_FIELDS)

    def _change_request(self, number: int, fields: str) -> tuple[dict[str, Any] | None, str]:
        """`gh pr view <n> [--repo R] --json <fields>` as an object, and a problem."""
        args = self._scoped(["pr", "view", str(number)], ["--json", fields])
        value, problem = self._read(args)
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, "`gh pr view` returned JSON that is not an object"
        return value, ""

    def change_request_text(self, number: int) -> tuple[tuple[str, str] | None, str]:
        args = self._scoped(["pr", "view", str(number)], ["--json", "title,body"])
        run, problem = self._run(args)
        if run is None:
            return None, problem
        if run.returncode:
            detail = " ".join((run.stderr or run.stdout or "").split())[:300]
            return None, detail or f"gh pr view exited {run.returncode}"
        try:
            data = json.loads(run.stdout or "null")
        except json.JSONDecodeError:
            data = None
        if not isinstance(data, dict):
            return None, f"gh pr view {number} did not return a title and body"
        return (str(data.get("title") or ""), str(data.get("body") or "")), ""

    def change_request_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        args = self._scoped(
            ["pr", "view", str(number)],
            ["--json", "comments", "-q", ".comments[].body"],
        )
        run, problem = self._run(args)
        if run is None:
            return (), problem
        if run.returncode:
            return (), self._failed(run, "gh pr view")
        return ((run.stdout or "") + (run.stderr or ""),), ""

    def changed_paths(self, number: int) -> tuple[tuple[tuple[str, ...], int] | None, str]:
        listing = f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100"
        run, problem = self._run(["api", "--paginate", listing])
        if run is None:
            return None, problem
        if run.returncode:
            return None, self._failed(run, "gh api")
        try:
            paths, listed = ProtectedPathsGuard().parse_listing(run.stdout or "")
        except (TypeError, ValueError) as error:
            unreadable = "`gh api` returned a file listing that could not be read"
            return None, f"{unreadable}: {error}"
        return (paths, listed), ""

    def open_change_request_numbers(self, *, base: str) -> tuple[tuple[int, ...], str]:
        args = self._scoped(
            ["pr", "list"],
            ["--base", base, "--state", "open", "--json", "number", "--jq", "sort_by(.number)"],
        )
        value, problem = self._read(args)
        return self._listed_numbers(value, problem)

    def open_change_request_between(self, *, base: str, head: str) -> tuple[int | None, str]:
        run, problem = self._run(
            self._scoped(
                ["pr", "list"],
                [
                    "--base",
                    base,
                    "--head",
                    head,
                    "--state",
                    "open",
                    "--json",
                    "number",
                    "--jq",
                    '.[0].number // ""',
                ],
            )
        )
        if run is None:
            return None, problem
        if run.returncode != 0:
            return None, self._failed(run, "gh pr list")
        out = (run.stdout or "").strip()
        return (int(out), "") if out.isdigit() else (None, "")

    def labelled_open_change_request_numbers(self, *, label: str) -> tuple[tuple[int, ...], str]:
        args = self._scoped(
            ["pr", "list"], ["--state", "open", "--label", label, "--json", "number"]
        )
        value, problem = self._read(args)
        return self._listed_numbers(value, problem)

    @staticmethod
    def _listed_numbers(value: Any, problem: str) -> tuple[tuple[int, ...], str]:
        if problem:
            return (), problem
        if value is None:
            return (), ""
        if not isinstance(value, list):
            return (), "`gh pr list` returned JSON that is not a list"
        numbers = tuple(
            item["number"]
            for item in value
            if isinstance(item, dict) and isinstance(item.get("number"), int)
        )
        return numbers, ""

    def open_change_request_branches(self, *, limit: int) -> tuple[tuple[ChangeRequest, ...], str]:
        value, problem = self._read(
            self._scoped(
                ["pr", "list"],
                [
                    "--state",
                    "open",
                    "--limit",
                    str(limit),
                    "--json",
                    "number,headRefName,isCrossRepository",
                ],
            )
        )
        if problem:
            return (), problem
        if value is None:
            return (), ""
        if not isinstance(value, list):
            return (), "`gh pr list` returned JSON that is not a list"
        requests = tuple(
            ChangeRequest(
                number=item["number"],
                head_ref=str(item.get("headRefName") or ""),
                head_sha="",
                base_ref="",
                cross_repository=bool(item.get("isCrossRepository")),
            )
            for item in value
            if isinstance(item, dict) and isinstance(item.get("number"), int)
        )
        return requests, ""

    def wait_for_checks(
        self, number: int, *, interval_seconds: int, timeout_seconds: int
    ) -> tuple[bool, str]:
        # `gh pr checks --watch` has no timeout flag, and promotion never set one.
        run, problem = self._run(
            self._scoped(
                ["pr", "checks", str(number)],
                ["--watch", "--interval", str(interval_seconds)],
            )
        )
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        return False, self._failed(run, "gh pr checks", with_stdout=True)

    def _acted(self, args: list[str], label: str) -> tuple[bool, str]:
        run, problem = self._run(args)
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        return False, self._failed(run, label)

    def mark_ready(self, number: int) -> tuple[bool, str]:
        return self._acted(self._scoped(["pr", "ready", str(number)], []), "gh pr ready")

    def close_change_request(self, number: int) -> tuple[bool, str]:
        return self._acted(self._scoped(["pr", "close", str(number)], []), "gh pr close")

    def comment_on_change_request(self, number: int, body: str) -> tuple[bool, str]:
        args = self._scoped(["pr", "comment", str(number)], ["--body", body])
        return self._acted(args, "gh pr comment")

    def update_change_request_branch(self, number: int) -> tuple[bool, str]:
        name, problem = self.repository_name()
        if problem:
            return False, problem
        run, problem = self._run(
            ["api", f"repos/{name}/pulls/{number}/update-branch", "--method", "PUT"]
        )
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        lines = (run.stderr or "").strip().splitlines()
        return False, lines[-1] if lines else "refused"

    def fork_clone_url(self, owner: str, name: str) -> tuple[str, str]:
        if not owner or not name:
            return "", "the change request names no fork repository"
        return f"https://{GitHubForge.GH_DEFAULT_HOST}/{owner}/{name}.git", ""

    def update_change_request(self, number: int, *, title: str, body: str) -> tuple[bool, str]:
        run, problem = self._run(
            self._scoped(["pr", "edit", str(number)], ["--title", title, "--body", body])
        )
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        detail = self._collapsed(run, "gh pr edit")
        if not GitHubForge._PROJECTS_CLASSIC.search(detail):
            return False, detail
        # `{owner}` and `{repo}` are gh's own placeholders, filled from the clone at `root`
        # exactly as `gh pr edit` resolved it; no `--repo` here, as today.
        patch, problem = self._run(
            [
                "api",
                f"repos/{{owner}}/{{repo}}/pulls/{number}",
                "--method",
                "PATCH",
                "-f",
                f"title={title}",
                "-f",
                f"body={body}",
            ]
        )
        if patch is not None and patch.returncode == 0:
            return True, ""
        fallback = self._collapsed(patch, "gh api") if patch is not None else problem
        return False, f"{detail}; the REST fallback failed too \u2014 {fallback}"

    @staticmethod
    def _collapsed(run: subprocess.CompletedProcess[str], label: str) -> str:
        text = " ".join(((run.stderr or run.stdout) or "").split())[:300]
        return text or f"{label} exited {run.returncode}"

    def merge_change_request(
        self,
        number: int,
        *,
        method: str,
        commit_body: str | None = None,
        bypass_rules: bool = False,
    ) -> tuple[bool, str]:
        args = self._scoped(["pr", "merge", str(number)], [f"--{method}"])
        if commit_body is not None:
            args += ["--body", commit_body]
        if bypass_rules:
            args += ["--admin"]
        run, problem = self._run(args)
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        return False, self._failed(run, "gh pr merge", with_stdout=True)

    def create_change_request(
        self, *, base: str, head: str, title: str, body: str, draft: bool = False
    ) -> tuple[int | None, str]:
        options = ["--base", base, "--head", head, "--title", title, "--body", body]
        if draft:
            options.append("--draft")
        run, problem = self._run(self._scoped(["pr", "create"], options))
        if run is None:
            return None, problem
        if run.returncode != 0:
            return None, self._failed(run, "gh pr create")
        tail = (run.stdout or "").strip().rsplit("/", 1)[-1]
        digits = "".join(c for c in tail if c.isdigit())
        if not digits:
            return None, "`gh pr create` printed no pull request number"
        return int(digits), ""

    def add_label(self, number: int, label: str) -> tuple[bool, str]:
        args = self._scoped(["pr", "edit", str(number)], ["--add-label", label])
        return self._acted(args, "gh pr edit")

    def remove_label(self, number: int, label: str) -> tuple[bool, str]:
        args = self._scoped(["pr", "edit", str(number)], ["--remove-label", label])
        return self._acted(args, "gh pr edit")

    def create_label(
        self, name: str, *, colour: str, description: str, update_existing: bool
    ) -> tuple[bool, str]:
        args = self._scoped(
            ["label", "create", name], ["--color", colour, "--description", description]
        )
        if update_existing:
            args += ["--force"]
        return self._acted(args, "gh label create")

    def comment_on_issue(self, number: int, body: str) -> tuple[bool, str]:
        args = self._scoped(["issue", "comment", str(number)], ["--body", body])
        return self._acted(args, "gh issue comment")

    def create_issue_comment(self, number: int, body: str) -> tuple[str, str]:
        name, problem = self.repository_name()
        if problem:
            return "", problem
        route = f"repos/{name}/issues/{number}/comments"
        # --raw-field, never --field: gh reads a --field value starting with `@` as a file.
        value, problem = self._read(
            ["api", route, "--method", "POST", "--raw-field", f"body={body}"]
        )
        if problem:
            return "", problem
        if not isinstance(value, dict) or not value.get("id"):
            return "", "GitHub did not return the new comment's id"
        return str(value["id"]), ""

    def update_comment(self, comment: Mapping[str, Any], body: str) -> tuple[bool, str]:
        if comment.get("databaseId") is not None:
            name, problem = self.repository_name()
            if problem:
                return False, problem
            route = f"repos/{name}/issues/comments/{comment['databaseId']}"
            args = ["api", route, "--method", "PATCH", "--field", f"body={body}"]
        else:
            node = comment.get("id")
            if not node:
                return False, "comment has no ID"
            args = [
                "api",
                "graphql",
                "--field",
                f"query={GitHubForge.UPDATE_COMMENT_MUTATION}",
                "--field",
                f"id={node}",
                "--field",
                f"body={body}",
            ]
        return self._acted(args, "gh api")

    def issue_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        value, problem = self._read(
            self._scoped(["issue", "view", str(number)], ["--json", GitHubForge.ISSUE_FACT_FIELDS])
        )
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, "`gh issue view` returned JSON that is not an object"
        return value, ""

    def subject_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        value, problem = self._read(
            self._scoped(
                ["issue", "view", str(number)], ["--json", GitHubForge.SUBJECT_FACT_FIELDS]
            )
        )
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, "`gh issue view` returned JSON that is not an object"
        segments = [part for part in urlparse(str(value.get("url") or "")).path.split("/") if part]
        is_pull = len(segments) >= 2 and segments[-2] == "pull"
        return {**value, "isPullRequest": is_pull}, ""

    def open_issues(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        value, problem = self._read(
            self._scoped(
                ["issue", "list"],
                ["--state", "open", "--limit", str(limit), "--json", GitHubForge.ISSUE_FACT_FIELDS],
            )
        )
        if problem:
            return (), problem
        if value is None:
            return (), ""
        if not isinstance(value, list):
            return (), "`gh issue list` returned JSON that is not a list"
        return tuple(item for item in value if isinstance(item, dict)), ""

    def open_issue_bodies(self) -> tuple[tuple[dict[str, Any], ...], str]:
        name, problem = self.repository_name()
        if problem:
            return (), problem
        rows, problem = self._paginated(f"repos/{name}/issues?state=open&per_page=100")
        return tuple(
            {"number": int(row["number"]), "body": str(row.get("body") or "")}
            for row in rows
            if "pull_request" not in row
        ), problem

    def open_issue_summaries(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        value, problem = self._read(
            self._scoped(
                ["issue", "list"],
                ["--state", "open", "--limit", str(limit), "--json", GitHubForge.SUMMARY_FIELDS],
            )
        )
        if problem:
            return (), problem
        if value is None:
            return (), ""
        if not isinstance(value, list):
            return (), "`gh issue list` returned JSON that is not a list"
        return tuple(item for item in value if isinstance(item, dict)), ""

    def issue_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        name, problem = self.repository_name()
        if problem:
            return (), problem
        rows, problem = self._paginated(f"repos/{name}/issues/{number}/comments?per_page=100")
        return tuple(str(row.get("body") or "") for row in rows), problem

    def create_issue(self, title: str, body: str, labels: Sequence[str]) -> tuple[int | None, str]:
        payload: dict[str, Any] = {"title": title, "body": body}
        if labels:
            payload["labels"] = list(labels)
        value, problem = self._send_json("issues", "POST", payload)
        if problem:
            return None, problem
        number = value.get("number") if isinstance(value, dict) else None
        if not isinstance(number, int):
            return None, "`gh api` did not name the issue it opened"
        return number, ""

    def update_issue(self, number: int, title: str, body: str) -> tuple[bool, str]:
        _, problem = self._send_json(f"issues/{number}", "PATCH", {"title": title, "body": body})
        return not problem, problem

    def close_issue(self, number: int) -> tuple[bool, str]:
        closed = {"state": "closed", "state_reason": "completed"}
        _, problem = self._send_json(f"issues/{number}", "PATCH", closed)
        return not problem, problem

    def edit_issue_labels(
        self, number: int, *, add: Sequence[str], remove: Sequence[str]
    ) -> tuple[bool, str]:
        changes: list[str] = []
        for flag, labels in (("--remove-label", remove), ("--add-label", add)):
            for label in labels:
                changes += [flag, label]
        return self._acted(self._scoped(["issue", "edit", str(number)], changes), "gh issue edit")

    def _paginated(self, path: str) -> tuple[list[dict[str, Any]], str]:
        """Every object `gh api --paginate` lists at `path`, and a problem."""
        run, problem = self._run(["api", "--paginate", path])
        if run is None:
            return [], problem
        if run.returncode:
            return [], f"gh api {path}: {(run.stderr or '').strip()}"
        try:
            return PaginatedJson.decode(run.stdout or ""), ""
        except (TypeError, ValueError) as error:
            return [], f"`gh api {path}` returned a listing that could not be read: {error}"

    def _send_json(self, suffix: str, method: str, payload: Mapping[str, Any]) -> tuple[Any, str]:
        name, problem = self.repository_name()
        if problem:
            return None, problem
        args = ["api", f"repos/{name}/{suffix}", "--method", method, "--input", "-"]
        return self._read(args, stdin=json.dumps(payload))

    def review_comment(self, number: int, comment_id: str) -> tuple[dict[str, Any] | None, str]:
        # The endpoint is repository-wide, so `number` is unused: the caller checks the
        # comment's `pull_request_url` against the change request it expects.
        name, problem = self.repository_name()
        if problem:
            return None, problem
        value, problem = self._read(["api", f"repos/{name}/pulls/comments/{comment_id}"])
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, "`gh api` returned a review comment that is not an object"
        return value, ""

    def review_thread_page(self, head_ref: str, cursor: str) -> tuple[dict[str, Any], str]:
        name, problem = self.repository_name()
        if problem:
            return {}, problem
        owner, _, repo = name.partition("/")
        args = [
            "api",
            "graphql",
            "--raw-field",
            f"query={GitHubForge.REVIEW_THREADS_QUERY}",
            "--raw-field",
            f"owner={owner}",
            "--raw-field",
            f"name={repo}",
            "--raw-field",
            f"branch={head_ref}",
        ]
        if cursor:
            args += ["--raw-field", f"after={cursor}"]
        value, problem = self.transport.survey(args, cwd=self.root)
        if problem:
            return {}, problem
        if not isinstance(value, dict):
            return {}, "`gh api graphql` returned a JSON list where an object was expected"
        return value, ""

    def branch_rules(self, name: str, branch: str) -> tuple[dict[str, Any] | None, str]:
        repository, problem = self.repository_name()
        if problem:
            return None, problem
        path = f"repos/{repository}/rulesets"
        listing, problem = self._read(["api", path])
        if problem:
            return None, problem
        if listing is not None and not isinstance(listing, list):
            return None, f"`gh api {path}` did not answer a list"
        for item in listing or []:
            if isinstance(item, dict) and item.get("name") == name:
                document, problem = self._read(["api", f"{path}/{item['id']}"])
                if problem:
                    return None, problem
                return (document if isinstance(document, dict) else None), ""
        return None, ""

    def branch_access(self, branch: str) -> tuple[BranchAccess | None, str]:
        """GitHub matches rules by name pattern, so a branch that does not exist yet is answered
        with the rules that would govern it, never `(None, "")`."""
        name, problem = self.repository_name()
        if problem:
            return None, problem
        repository, problem = self._read(["api", f"repos/{name}"])
        if problem:
            return None, problem
        permissions = repository.get("permissions") if isinstance(repository, dict) else None
        can_merge: bool | None = None
        stated = "not stated"
        if isinstance(permissions, dict):
            held = sorted(key for key, value in permissions.items() if value is True)
            can_merge = any(key in held for key in ("admin", "maintain", "push"))
            stated = ", ".join(held) or "none"
        path = f"repos/{name}/rules/branches/{quote(branch, safe='')}"
        rules, problem = self._read(["api", path])
        if problem:
            return None, problem
        if not isinstance(rules, list):
            return None, f"`gh api {path}` did not answer a list"
        ids = sorted(
            {
                rule["ruleset_id"]
                for rule in rules
                if isinstance(rule, dict) and isinstance(rule.get("ruleset_id"), int)
            }
        )
        can_bypass, answers, problem = self._bypass(name, ids)
        if problem:
            return None, problem
        basis = f"GitHub: repository permissions {stated}; {len(ids)} ruleset(s) govern {branch}"
        if answers:
            basis += f"; current_user_can_bypass: {', '.join(answers)}"
        # The same repository roles that may merge may push.
        access = BranchAccess(branch, can_merge, bool(rules), can_bypass, basis, can_push=can_merge)
        return access, ""

    def _bypass(self, name: str, ids: Sequence[int]) -> tuple[bool | None, list[str], str]:
        """Whether every ruleset in `ids` lets this identity past, what each said, a problem."""
        answers: list[str] = []
        for ruleset_id in ids:
            ruleset, problem = self._read(["api", f"repos/{name}/rulesets/{ruleset_id}"])
            if problem:
                return None, answers, problem
            answer = ruleset.get("current_user_can_bypass") if isinstance(ruleset, dict) else None
            answers.append(answer if isinstance(answer, str) else "not stated")
        if "never" in answers:
            return False, answers, ""
        if answers and all(answer in self.BYPASSING for answer in answers):
            return True, answers, ""
        return None, answers, ""

    def token_scopes(self) -> tuple[frozenset[str] | None, str]:
        run, problem = self._run(["api", "user", "--include"])
        if run is None:
            return None, problem
        if run.returncode != 0:
            return None, self._failed(run, "gh api user")
        for line in run.stdout.splitlines():
            if not line.strip():
                break  # the headers end at the first blank line
            name, _, value = line.partition(":")
            if name.strip().lower() == "x-oauth-scopes":
                return frozenset(s.strip() for s in value.split(",") if s.strip()), ""
        return None, ""

    def create_branch_rules(self, document: dict[str, Any]) -> tuple[bool, str]:
        return self._write_rules("", "POST", document)

    def update_branch_rules(self, rules_id: str, document: dict[str, Any]) -> tuple[bool, str]:
        return self._write_rules(f"/{rules_id}", "PUT", document)

    def _write_rules(self, suffix: str, method: str, document: dict[str, Any]) -> tuple[bool, str]:
        repository, problem = self.repository_name()
        if problem:
            return False, problem
        args = ["api", f"repos/{repository}/rulesets{suffix}", "--method", method]
        # `gh api` ignores stdin unless told to read it; the body would be silently empty.
        run, problem = self._run([*args, "--input", "-"], stdin=json.dumps(document))
        if run is None:
            return False, problem
        if run.returncode == 0:
            return True, ""
        label = " ".join((self.transport.executable, *args))
        return False, f"{label}: {(run.stderr or '').strip()}"
