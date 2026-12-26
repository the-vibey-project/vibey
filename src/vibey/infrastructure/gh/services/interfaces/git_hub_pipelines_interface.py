# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GitHubPipelinesInterface(Protocol):
    """A repository's workflow runs and commit history on GitHub. Every verb answers
    `(value, problem)`; a non-empty problem says the forge could not be asked."""

    repository: str

    def run(self, run_id: int | str) -> tuple[Any, str]:
        """One workflow run."""
        ...

    def branch(self, name: str) -> tuple[Any, str]:
        """One branch and its tip."""
        ...

    def last_successful_runs(self, workflow: str, branch: str, event: str) -> tuple[Any, str]:
        """The newest successful run of `workflow` on `branch` for `event`."""
        ...

    def workflow_runs(
        self, workflow: int | str, *, page: int, status: str = ...
    ) -> tuple[Any, str]:
        """One page of a workflow's runs, newest first."""
        ...

    def run_jobs_page(self, run_id: object) -> tuple[Any, str]:
        """The first page of a run's jobs, as the API's envelope."""
        ...

    def run_jobs(self, run_id: int) -> tuple[list[dict[str, Any]], str]:
        """Every job of a run."""
        ...

    def job_log(self, job_id: object) -> tuple[str | None, str]:
        """One job's log."""
        ...

    def compare(self, spec: str, *, page: int) -> tuple[Any, str]:
        """One page of the commits in the range `base...head`."""
        ...

    def commit(self, sha: str) -> tuple[Any, str]:
        """One commit."""
        ...

    def run_artifacts(self, run_id: int) -> tuple[Any, str]:
        """The artifacts a run left."""
        ...

    def download_artifact(self, run_id: int, name: str, directory: str) -> tuple[bool, str]:
        """Download the artifact `name` of a run into `directory`."""
        ...
