# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from operator import methodcaller
from typing import Any

from vibey.infrastructure.gh.models.commit_range import CommitRange
from vibey.infrastructure.gh.models.commit_record import CommitRecord
from vibey.infrastructure.gh.models.position import Position
from vibey.infrastructure.gh.services.announce import Announce
from vibey.infrastructure.gh.services.announce_request import AnnounceRequest
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.git_hub_pipelines_interface import (
    GitHubPipelinesInterface,
)
from vibey.infrastructure.gh.services.interfaces.release_history_interface import (
    ReleaseHistoryInterface,
)


class ReleaseHistory(ReleaseHistoryInterface):
    """Implements `ReleaseHistoryInterface` over the GitHub adapter's pipeline verbs.

    A position is either KNOWN, or not known for one of two reasons, and they are kept apart
    because they call for opposite things (10.g). A source that could not be READ (the API
    erred, answered something malformed, a run's jobs or its commit could not be listed)
    leaves the watermark where it was: nothing this run does may be recorded. A history that
    was read and holds no usable position (no earlier accepted announcement, none within the
    API's window, more unaccepted runs than `candidates` in a row) is structural: this run
    re-anchors on its own commit and says so, since reading again would find the same thing.
    """

    def __init__(
        self,
        repository: str,
        run_id: str,
        *,
        pipelines: GitHubPipelinesInterface | None = None,
        pages: int = 10,
        candidates: int = 20,
    ) -> None:
        self._repository = repository
        self._run_id = run_id
        self._injected = pipelines
        self._pages = min(pages, Announce.API_RUN_WINDOW // 100)
        self._candidates = candidates

    @property
    def _pipelines(self) -> GitHubPipelinesInterface:
        return self._injected or ForgeSelector().pipelines(repository=self._repository)

    def _ask(
        self, question: Callable[[GitHubPipelinesInterface], tuple[Any, str]]
    ) -> tuple[Any, str]:
        """An answer or a problem; a declared forge with no such history is a problem too."""
        try:
            pipelines = self._pipelines
        except ValueError as error:
            return None, str(error)
        return question(pipelines)

    @staticmethod
    def _unread(reason: str) -> Position:
        return Position(None, reason, structural=False)

    def previous_position(self, branch: str, head: str) -> Position:
        if not self._run_id.isdigit():
            return self._unread("this run's id is unknown, so its workflow cannot be asked")
        run, problem = self._ask(lambda forge: forge.run(self._run_id))
        workflow = run.get("workflow_id") if isinstance(run, dict) else None
        if problem or not isinstance(workflow, int):
            return self._unread(
                f"the Actions API did not name this workflow ({problem or 'no id'})"
            )
        unaccepted = 0
        for page in range(1, self._pages + 1):
            data, problem = self._ask(
                methodcaller("workflow_runs", workflow, page=page, status="success")
            )
            runs = data.get("workflow_runs") if isinstance(data, dict) else None
            if problem or not isinstance(runs, list):
                return self._unread(
                    f"the Actions API did not list earlier runs ({problem or 'malformed'})"
                )
            for candidate in runs:
                match = Announce.RUN_TITLE.search(str(candidate.get("display_title", "")))
                if match is None or match["branch"] != branch:
                    continue
                announced, why = self._announced(candidate.get("id"))
                if why:
                    return self._unread(why)
                if announced:
                    return self._resolve(match["ref"])
                unaccepted += 1
                if unaccepted >= self._candidates:
                    return Position(
                        None,
                        f"{unaccepted} runs for {branch} since the last accepted announcement",
                        structural=True,
                    )
            if len(runs) < 100:
                return Position(
                    None, f"no earlier announcement is recorded for {branch}", structural=True
                )
        window = self._pages * 100
        beyond = " (the API's window)" if window == Announce.API_RUN_WINDOW else ""
        return Position(
            None,
            f"no accepted announcement for {branch} in the last {window} runs{beyond}",
            structural=True,
        )

    def _announced(self, run_id: object) -> tuple[bool, str]:
        """Whether run `run_id`'s announcement was accepted, or why that cannot be read."""
        data, problem = self._ask(lambda forge: forge.run_jobs_page(run_id))
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if problem or not isinstance(jobs, list):
            return False, (
                f"the Actions API did not list run {run_id}'s jobs ({problem or 'malformed'})"
            )
        accepted = any(
            step.get("name") == Announce.ANNOUNCED_STEP and step.get("conclusion") == "success"
            for job in jobs
            for step in job.get("steps") or []
        )
        return accepted, ""

    def _resolve(self, ref: str) -> Position:
        """A run title's reference as a commit: a commit already, or a release run's."""
        if len(ref) == 40 and not ref.isdigit():
            return Position(ref)
        run, problem = self._ask(lambda forge: forge.run(ref))
        sha = run.get("head_sha") if isinstance(run, dict) else None
        if problem or not isinstance(sha, str) or not Announce._SHA.fullmatch(sha):
            return self._unread(f"release run {ref} names no commit ({problem or 'no head_sha'})")
        return Position(sha)

    def compare(self, base: str, head: str) -> tuple[CommitRange | None, str]:
        if not (AnnounceRequest.refname(base) and AnnounceRequest.refname(head)):
            return None, f"{base!r}...{head!r} is not a range of git references"
        # A branch or tag may hold `/`; encoded, it stays one path segment of the API's URL.
        spec = f"{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}"
        status, total, html_url = "", 0, ""
        commits: list[CommitRecord] = []
        for page in range(1, self._pages + 1):
            data, problem = self._ask(methodcaller("compare", spec, page=page))
            if problem or not isinstance(data, dict):
                return None, f"the compare API did not answer for {base}...{head} ({problem})"
            if page == 1:
                status = str(data.get("status", ""))
                total = int(data.get("total_commits", 0))
                html_url = str(data.get("html_url", ""))
            batch = data.get("commits") or []
            commits.extend(
                CommitRecord(
                    str(item.get("sha", "")), str((item.get("commit") or {}).get("message", ""))
                )
                for item in batch
            )
            if not batch or len(commits) >= total:
                break
        return CommitRange(status, total, tuple(commits), html_url), ""

    def commit(self, sha: str) -> tuple[CommitRecord | None, str]:
        data, problem = self._ask(lambda forge: forge.commit(sha))
        if problem or not isinstance(data, dict):
            return None, f"the commits API did not answer for {sha[:12]} ({problem})"
        return CommitRecord(sha, str((data.get("commit") or {}).get("message", ""))), ""
