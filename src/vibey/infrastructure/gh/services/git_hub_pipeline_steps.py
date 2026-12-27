# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The GitHub verbs a workflow step needs beyond the neutral forge verbs (#2641, ADR-0017).

Check runs, Actions runs and artifacts, repository settings and the like, spoken as the `gh`
command lines the managed workflow templates run today. No other forge implements them:
`ForgeSelector.pipeline_steps` refuses a repository that declares one, so it is told so
rather than answered with nothing. Every verb answers `(value, problem)`; `(None, "")` says
the forge answered that there is no such object (HTTP 404).
"""

from __future__ import annotations

import base64
import binascii
import json
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import (
    GhTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipeline_steps_interface import (
    GitHubPipelineStepsInterface,
)
from vibey.infrastructure.gh.services.paginated_json import PaginatedJson


@dataclass(frozen=True)
class GitHubPipelineSteps(GitHubPipelineStepsInterface):
    """One GitHub repository, reached through `gh` run in its clone at `root`."""

    SECURITY_SETTINGS = ("vulnerability-alerts", "automated-security-fixes")

    COLLECTIONS = ("releases", "deployments")

    transport: GhTransportInterface = field(repr=False)
    repository: str
    root: WorkingDirectory | None = None

    def dispatch_workflow(
        self, workflow: str, *, ref: str, fields: Sequence[str]
    ) -> tuple[bool, str]:
        args = ["workflow", "run", workflow, "--repo", self.repository]
        if ref:
            args += ["--ref", ref]
        for pair in fields:
            args += ["-f", pair]
        return self._done(args)

    def create_check_run(
        self, name: str, *, sha: str, conclusion: str, title: str, summary: str
    ) -> tuple[bool, str]:
        args = ["api", f"{self._path}/check-runs", "--method", "POST"]
        for pair in (
            f"name={name}",
            f"head_sha={sha}",
            "status=completed",
            f"conclusion={conclusion}",
            f"output[title]={title}",
            f"output[summary]={summary}",
        ):
            args += ["-f", pair]
        return self._done(args)

    def check_runs(self, sha: str) -> tuple[list[dict[str, Any]] | None, str]:
        route = f"{self._path}/commits/{sha}/check-runs?per_page=100"
        done = self._run(["api", "--paginate", route, "--jq", ".check_runs"])
        if done.returncode:
            return None, self._said(done)
        try:
            return PaginatedJson.decode(done.stdout), ""
        except (TypeError, ValueError) as error:
            return None, f"gh api {route}: {error}"

    def commit_change_request(self, sha: str, *, open_only: bool) -> tuple[int | None, str]:
        value, problem = self._object(f"commits/{sha}/pulls", list)
        if problem or value is None:
            return None, problem
        for pull in value:
            if isinstance(pull, dict) and (not open_only or pull.get("state") == "open"):
                number = pull.get("number")
                if isinstance(number, int):
                    return number, ""
        return None, ""

    def branch_head(self, branch: str) -> tuple[str | None, str]:
        value, problem = self._object(f"git/ref/heads/{branch}", dict)
        if problem or value is None:
            return None, problem
        target = value.get("object")
        sha = target.get("sha") if isinstance(target, dict) else None
        if not isinstance(sha, str):
            return None, f"the reference for {branch} could not be read"
        return sha, ""

    def branch_protected(self, branch: str) -> tuple[bool | None, str]:
        value, problem = self._object(f"branches/{quote(branch, safe='')}", dict)
        if problem or value is None:
            return None, problem
        return value.get("protected") is True, ""

    def compare_status(self, base: str, head: str) -> tuple[str | None, str]:
        value, problem = self._object(f"compare/{base}...{head}", dict)
        if problem or value is None:
            return None, problem
        status = value.get("status")
        if not isinstance(status, str):
            return None, "the comparison did not report a status"
        return status, ""

    def compare_diff(self, base: str, head: str) -> tuple[str | None, str]:
        route = f"{self._path}/compare/{base}...{head}"
        return self._text(["api", route, "-H", "Accept: application/vnd.github.v3.diff"])

    def change_request_diff(self, number: int) -> tuple[str | None, str]:
        return self._text(["pr", "diff", str(number), "--repo", self.repository])

    def present_paths(self, number: int) -> tuple[list[str] | None, str]:
        route = f"{self._path}/pulls/{number}/files?per_page=100"
        done = self._run(["api", "--paginate", route])
        if done.returncode:
            return None, self._said(done)
        try:
            files = PaginatedJson.decode(done.stdout)
        except (TypeError, ValueError) as error:
            return None, f"gh api {route}: {error}"
        return [str(item["filename"]) for item in files if item.get("status") != "removed"], ""

    def change_request_origin(self, number: int) -> tuple[dict[str, str] | None, str]:
        args = ["pr", "view", str(number), "--repo", self.repository, "--json"]
        done = self._run([*args, "baseRefOid,headRepository,headRepositoryOwner"])
        if done.returncode:
            return None, self._said(done)
        try:
            value = json.loads(done.stdout)
            head = value.get("headRepository") or {}
            owner = value.get("headRepositoryOwner") or {}
            name = str(head.get("nameWithOwner") or "")
            if not name and head.get("name") and owner.get("login"):
                name = f"{owner['login']}/{head['name']}"
            return {"baseRefOid": str(value["baseRefOid"]), "headRepository": name}, ""
        except (ValueError, KeyError, TypeError, AttributeError):
            return None, "`gh pr view` returned an origin that could not be read"

    def file_content(self, path: str, *, ref: str) -> tuple[bytes | None, str]:
        route = f"contents/{quote(path)}?ref={quote(ref, safe='')}"
        value, problem = self._object(route, dict)
        if problem or value is None:
            return None, problem
        if value.get("encoding") != "base64" and value.get("sha"):
            # Past 1 MB the contents API sends no content; the blob API still does.
            value, problem = self._object(f"git/blobs/{value['sha']}", dict)
            if problem or value is None:
                return None, problem
        if value.get("encoding") != "base64":
            return None, f"{path} is not a file the forge sends content for"
        try:
            return base64.b64decode(str(value.get("content", ""))), ""
        except binascii.Error as error:
            return None, f"{path} arrived with unreadable content: {error}"

    def run_record(self, run_id: int) -> tuple[dict[str, Any] | None, str]:
        return self._object(f"actions/runs/{run_id}", dict)

    def run_ids(
        self, *, workflow: str, branch: str, commit: str, status: str, limit: int
    ) -> tuple[list[int] | None, str]:
        args = ["run", "list", "--repo", self.repository, "--limit", str(limit)]
        for flag, value in (
            ("--workflow", workflow),
            ("--branch", branch),
            ("--commit", commit),
            ("--status", status),
        ):
            if value:
                args += [flag, value]
        done = self._run([*args, "--json", "databaseId"])
        if done.returncode:
            return None, self._said(done)
        try:
            return [int(row["databaseId"]) for row in json.loads(done.stdout)], ""
        except (ValueError, KeyError, TypeError):
            return None, "`gh run list` returned a listing that could not be read"

    def failed_log(self, run_id: int) -> tuple[str | None, str]:
        return self._text(["run", "view", str(run_id), "--repo", self.repository, "--log-failed"])

    def download_artifact(self, run_id: int, name: str, directory: str) -> tuple[bool, str]:
        args = ["run", "download", str(run_id), "--name", name, "--dir", directory]
        return self._done([*args, "--repo", self.repository])

    def upload_release_assets(self, tag: str, files: Sequence[str]) -> tuple[bool, str]:
        args = ["release", "upload", tag, *files, "--clobber", "--repo", self.repository]
        return self._done(args)

    def has_any(self, collection: str) -> tuple[bool | None, str]:
        value, problem = self._object(f"{collection}?per_page=1", list)
        if problem or value is None:
            return None, problem
        return bool(value), ""

    def repository_settings(self) -> tuple[dict[str, Any] | None, str]:
        return self._object("", dict)

    def update_repository(self, settings: Mapping[str, Any]) -> tuple[bool, str]:
        args = ["api", self._path, "--method", "PATCH", "--input", "-"]
        return self._done(args, stdin=json.dumps(dict(settings)))

    def topics(self) -> tuple[list[str] | None, str]:
        value, problem = self._object("topics", dict)
        if problem or value is None:
            return None, problem
        names = value.get("names")
        if not isinstance(names, list):
            return None, "the forge did not list the topics"
        return sorted(str(name) for name in names), ""

    def replace_topics(self, names: Sequence[str]) -> tuple[bool, str]:
        args = ["api", f"{self._path}/topics", "--method", "PUT", "--input", "-"]
        return self._done(args, stdin=json.dumps({"names": list(names)}))

    def security_setting(self, name: str) -> tuple[bool | None, str]:
        done = self._run(["api", f"{self._path}/{name}"])
        if done.returncode:
            if self._absent(done):
                return False, ""
            return None, self._said(done)
        # `vulnerability-alerts` answers with no body; the other says `enabled`.
        try:
            body = json.loads(done.stdout) if done.stdout.strip() else {}
        except ValueError:
            return None, f"`gh api` returned a {name} answer that is not JSON"
        return not (isinstance(body, dict) and body.get("enabled") is False), ""

    def set_security_setting(self, name: str, enabled: bool) -> tuple[bool, str]:
        method = "PUT" if enabled else "DELETE"
        return self._done(["api", f"{self._path}/{name}", "--method", method])

    def permission(self, user: str) -> tuple[str | None, str]:
        value, problem = self._object(f"collaborators/{user}/permission", dict)
        if problem or value is None:
            return None, problem
        granted = value.get("permission")
        if not isinstance(granted, str):
            return None, f"the forge did not report {user}'s permission"
        return granted, ""

    def setup_git_credentials(self) -> tuple[bool, str]:
        return self._done(["auth", "setup-git"])

    @property
    def _path(self) -> str:
        return f"repos/{self.repository}"

    def _run(
        self, args: Sequence[str], *, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        """The finished `gh`; a client that is not installed exits 127 and says so."""
        try:
            return self.transport.run(args, cwd=self.root, stdin=stdin)
        except FileNotFoundError:
            said = f"the GitHub CLI (`{self.transport.executable}`) is not installed"
            return subprocess.CompletedProcess(list(args), 127, "", said)

    def _done(self, args: Sequence[str], *, stdin: str | None = None) -> tuple[bool, str]:
        done = self._run(args, stdin=stdin)
        if done.returncode:
            return False, self._said(done)
        return True, ""

    def _text(self, args: Sequence[str]) -> tuple[str | None, str]:
        done = self._run(args)
        if done.returncode:
            return None, self._said(done)
        return done.stdout, ""

    def _object(self, suffix: str, kind: type) -> tuple[Any, str]:
        """The `kind` at `repos/<repository>/<suffix>`; `(None, "")` on HTTP 404."""
        route = f"{self._path}/{suffix}" if suffix else self._path
        done = self._run(["api", route])
        if done.returncode:
            return None, "" if self._absent(done) else self._said(done)
        try:
            value = json.loads(done.stdout)
        except ValueError:
            return None, f"`gh api {route}` returned output that is not JSON"
        if not isinstance(value, kind):
            return None, f"`gh api {route}` returned an unexpected shape"
        return value, ""

    @staticmethod
    def _absent(done: subprocess.CompletedProcess[str]) -> bool:
        return "HTTP 404" in (done.stderr or "")

    @staticmethod
    def _said(done: subprocess.CompletedProcess[str]) -> str:
        detail = (done.stderr or done.stdout or "").strip().splitlines()
        return detail[-1] if detail else f"gh exited {done.returncode}"
