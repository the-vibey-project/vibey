# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""GitHub Actions and commit history, as the automation reads them: the GitHub adapter's
pipeline verbs, spoken as the `gh` command lines that already ran.

These are GitHub's own objects (workflow runs, jobs, artifacts, the compare API), answered
in GitHub's own shapes, so no other forge implements them: `ForgeSelector.pipelines` refuses
a repository that declares another forge. Every verb answers `(value, problem)` and none
raises for a forge that could not be asked.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import (
    GhTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipelines_interface import (
    GitHubPipelinesInterface,
)
from vibey.infrastructure.gh.services.paginated_json import PaginatedJson


@dataclass(frozen=True)
class GitHubPipelines(GitHubPipelinesInterface):
    """One repository's runs on GitHub. An empty `repository` leaves `{owner}/{repo}` for
    `gh` to fill from the clone at `root`."""

    transport: GhTransportInterface = field(repr=False)
    repository: str = ""
    root: WorkingDirectory | None = None

    @property
    def _path(self) -> str:
        return f"repos/{self.repository or '{owner}/{repo}'}"

    def run(self, run_id: int | str) -> tuple[Any, str]:
        return self._json(f"{self._path}/actions/runs/{run_id}")

    def branch(self, name: str) -> tuple[Any, str]:
        return self._json(f"{self._path}/branches/{name}")

    def last_successful_runs(self, workflow: str, branch: str, event: str) -> tuple[Any, str]:
        return self._json(
            f"{self._path}/actions/workflows/{workflow}/runs"
            f"?branch={quote(branch, safe='')}&event={quote(event, safe='')}"
            "&status=success&per_page=1"
        )

    def workflow_runs(self, workflow: int | str, *, page: int, status: str = "") -> tuple[Any, str]:
        filtered = f"status={status}&" if status else ""
        return self._json(
            f"{self._path}/actions/workflows/{workflow}/runs?{filtered}per_page=100&page={page}"
        )

    def run_jobs_page(self, run_id: object) -> tuple[Any, str]:
        return self._json(f"{self._path}/actions/runs/{run_id}/jobs?per_page=100")

    def run_jobs(self, run_id: int) -> tuple[list[dict[str, Any]], str]:
        path = f"{self._path}/actions/runs/{run_id}/jobs?per_page=100"
        done = self.transport.run(["api", "--paginate", path, "--jq", ".jobs"], cwd=self.root)
        if done.returncode:
            return [], f"gh api {path}: {done.stderr.strip()}"
        try:
            return PaginatedJson.decode(done.stdout), ""
        except (TypeError, ValueError) as error:
            return [], f"gh api {path}: {error}"

    def job_log(self, job_id: object) -> tuple[str | None, str]:
        path = f"{self._path}/actions/jobs/{job_id}/logs"
        done = self.transport.run(["api", path], cwd=self.root)
        if done.returncode:
            return None, f"gh api {path}: {done.stderr.strip()}"
        return done.stdout, ""

    def compare(self, spec: str, *, page: int) -> tuple[Any, str]:
        return self._json(f"{self._path}/compare/{spec}?per_page=100&page={page}")

    def commit(self, sha: str) -> tuple[Any, str]:
        return self._json(f"{self._path}/commits/{sha}")

    def run_artifacts(self, run_id: int) -> tuple[Any, str]:
        return self._json(f"{self._path}/actions/runs/{run_id}/artifacts?per_page=100")

    def download_artifact(self, run_id: int, name: str, directory: str) -> tuple[bool, str]:
        args: Sequence[str] = ["run", "download", str(run_id), "--name", name, "--dir", directory]
        if self.repository:
            args = [*args, "--repo", self.repository]
        done = self.transport.run(args, cwd=self.root)
        if done.returncode:
            said = (done.stderr or "").strip().splitlines()
            return False, said[-1] if said else str(done.returncode)
        return True, ""

    def _json(self, path: str) -> tuple[Any, str]:
        return self.transport.survey(["api", path], cwd=self.root)
