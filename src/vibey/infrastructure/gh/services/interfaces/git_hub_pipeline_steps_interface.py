# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `GitHubPipelineSteps` (vibey ADR-0016; #2641)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GitHubPipelineStepsInterface(Protocol):
    """One repository, asked for what a workflow step needs beyond the neutral forge verbs.

    Every verb answers `(value, problem)`. A problem means the forge could not be asked or
    refused. `(None, "")` means it answered that there is no such object.
    """

    def dispatch_workflow(
        self, workflow: str, *, ref: str, fields: Sequence[str]
    ) -> tuple[bool, str]:
        """Start `workflow`, on `ref` when given, with `name=value` inputs."""
        ...

    def create_check_run(
        self, name: str, *, sha: str, conclusion: str, title: str, summary: str
    ) -> tuple[bool, str]:
        """Record a completed check run on the commit `sha`."""
        ...

    def check_runs(self, sha: str) -> tuple[list[dict[str, Any]] | None, str]:
        """Every check run on the commit, all pages."""
        ...

    def commit_change_request(self, sha: str, *, open_only: bool) -> tuple[int | None, str]:
        """The first change request that holds the commit `sha`."""
        ...

    def branch_head(self, branch: str) -> tuple[str | None, str]:
        """The commit `branch` points at."""
        ...

    def branch_protected(self, branch: str) -> tuple[bool | None, str]:
        """Whether `branch` is protected."""
        ...

    def compare_status(self, base: str, head: str) -> tuple[str | None, str]:
        """`identical`, `ahead`, `behind` or `diverged`: `head` against `base`."""
        ...

    def compare_diff(self, base: str, head: str) -> tuple[str | None, str]:
        """The unified diff from the merge base of `base` and `head` to `head`."""
        ...

    def change_request_diff(self, number: int) -> tuple[str | None, str]:
        """A change request's unified diff."""
        ...

    def present_paths(self, number: int) -> tuple[list[str] | None, str]:
        """The paths a change request touches that its head still has."""
        ...

    def change_request_origin(self, number: int) -> tuple[dict[str, str] | None, str]:
        """`baseRefOid` and `headRepository` (`owner/name`) of a change request."""
        ...

    def file_content(self, path: str, *, ref: str) -> tuple[bytes | None, str]:
        """The bytes of the file at `path` in `ref`."""
        ...

    def run_record(self, run_id: int) -> tuple[dict[str, Any] | None, str]:
        """One workflow run."""
        ...

    def run_ids(
        self, *, workflow: str, branch: str, commit: str, status: str, limit: int
    ) -> tuple[list[int] | None, str]:
        """The ids of the runs that match every filter given, newest first."""
        ...

    def failed_log(self, run_id: int) -> tuple[str | None, str]:
        """The log of a run's failed steps."""
        ...

    def download_artifact(self, run_id: int, name: str, directory: str) -> tuple[bool, str]:
        """Download a run's artifact into `directory`."""
        ...

    def upload_release_assets(self, tag: str, files: Sequence[str]) -> tuple[bool, str]:
        """Attach `files` to the release `tag`, replacing assets of the same name."""
        ...

    def has_any(self, collection: str) -> tuple[bool | None, str]:
        """Whether the repository has at least one of `releases` or `deployments`."""
        ...

    def repository_settings(self) -> tuple[dict[str, Any] | None, str]:
        """The repository object with its settings."""
        ...

    def update_repository(self, settings: Mapping[str, Any]) -> tuple[bool, str]:
        """Change the repository settings named in `settings`."""
        ...

    def topics(self) -> tuple[list[str] | None, str]:
        """The repository's topics, sorted."""
        ...

    def replace_topics(self, names: Sequence[str]) -> tuple[bool, str]:
        """Make `names` the repository's topics."""
        ...

    def security_setting(self, name: str) -> tuple[bool | None, str]:
        """Whether the security feature `name` is on."""
        ...

    def set_security_setting(self, name: str, enabled: bool) -> tuple[bool, str]:
        """Turn the security feature `name` on or off."""
        ...

    def permission(self, user: str) -> tuple[str | None, str]:
        """`user`'s permission on the repository."""
        ...

    def setup_git_credentials(self) -> tuple[bool, str]:
        """Make `git` authenticate to this forge with the client's own token."""
        ...
