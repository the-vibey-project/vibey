# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface
from vibey.infrastructure.gh.services.interfaces.outcome_vocabulary_interface import (
    OutcomeVocabularyInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_outcome_reader_interface import (
    ReviewOutcomeReaderInterface,
)
from vibey.infrastructure.gh.services.outcome_table import OutcomeTable
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.run_record import RunRecord


class ReviewOutcomeReader(ReviewOutcomeReaderInterface):
    """Lists the review workflow's last runs and reads the record each one left. Read-only:
    every call is a GET through the forge client, and downloads land in a temporary
    directory that is removed afterwards.

    `repository` is `owner/name`; empty lets the forge client resolve it from the working
    directory, as `gh` does. `transport` is the seam every call goes through.
    """

    def __init__(
        self,
        repository: str = "",
        *,
        workflow: str = "pr-review.yml",
        transport: GhTransportInterface | None = None,
        vocabulary: OutcomeVocabularyInterface | None = None,
        clock: ReviewOutcome.Clock | None = None,
    ) -> None:
        self._repository = repository
        self._workflow = workflow
        self._gh = transport or GhTransport()
        self._vocabulary = vocabulary or ReviewOutcome.review_outcomes()
        self._clock = clock or time.time

    @property
    def _repo_path(self) -> str:
        return self._repository or "{owner}/{repo}"

    def _repo_flag(self) -> list[str]:
        return ["--repo", self._repository] if self._repository else []

    def list_runs(self, limit: int) -> list[Mapping[str, Any]]:
        """The workflow's newest `limit` runs, newest first, paging 100 at a time."""
        runs: list[Mapping[str, Any]] = []
        page = 1
        while len(runs) < limit:
            listed = self._gh.json(
                [
                    "api",
                    (
                        f"repos/{self._repo_path}/actions/workflows/{self._workflow}/runs"
                        f"?per_page=100&page={page}"
                    ),
                ]
            )
            batch = (listed or {}).get("workflow_runs") or []
            runs.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return runs[:limit]

    def read(self, run: Mapping[str, Any]) -> RunRecord:
        """The record `run` left: the gate's when there is one, else the evaluation's."""
        run_id = int(run["id"])
        created = str(run.get("created_at", ""))
        conclusion = str(run.get("conclusion") or run.get("status") or "")
        if run.get("status") not in (None, "completed"):
            return RunRecord(run_id, created, conclusion, ReviewOutcome.SOURCE_IN_PROGRESS)
        try:
            listed = self._gh.json(
                ["api", f"repos/{self._repo_path}/actions/runs/{run_id}/artifacts?per_page=100"]
            )
        except (RuntimeError, ValueError) as error:
            return RunRecord(
                run_id, created, conclusion, ReviewOutcome.SOURCE_UNREADABLE, problem=str(error)
            )
        artifacts = {item.get("name"): item for item in (listed or {}).get("artifacts") or []}
        for name, source in (
            (ReviewOutcome.OUTCOME_ARTIFACT, ReviewOutcome.SOURCE_GATE),
            (ReviewOutcome.LANE_ARTIFACT, ReviewOutcome.SOURCE_EVALUATE),
        ):
            artifact = artifacts.get(name)
            if artifact is None:
                continue
            if artifact.get("expired"):
                return RunRecord(
                    run_id,
                    created,
                    conclusion,
                    ReviewOutcome.SOURCE_EXPIRED,
                    problem=f"the {name} artifact has expired",
                )
            return self._download(run_id, created, conclusion, name, source)
        return RunRecord(
            run_id,
            created,
            conclusion,
            ReviewOutcome.SOURCE_NONE,
            problem="the run left no review record (it predates them, or ended first)",
        )

    def _download(
        self, run_id: int, created: str, conclusion: str, name: str, source: str
    ) -> RunRecord:
        with tempfile.TemporaryDirectory(prefix="vibey-gh-outcome-") as scratch:
            done = self._gh.run(
                ["run", "download", str(run_id), "--name", name, "--dir", scratch]
                + self._repo_flag()
            )
            if done.returncode != 0:
                said = (done.stderr or "").strip().splitlines()
                return RunRecord(
                    run_id,
                    created,
                    conclusion,
                    ReviewOutcome.SOURCE_UNREADABLE,
                    problem=f"could not download {name}: {said[-1] if said else done.returncode}",
                )
            path = Path(scratch) / ReviewOutcome.RECORD_FILE
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as error:
                return RunRecord(
                    run_id,
                    created,
                    conclusion,
                    ReviewOutcome.SOURCE_UNREADABLE,
                    problem=f"{name} holds no readable {ReviewOutcome.RECORD_FILE}: {error}",
                )
        if not isinstance(record, dict):
            return RunRecord(
                run_id,
                created,
                conclusion,
                ReviewOutcome.SOURCE_UNREADABLE,
                problem=f"{name} is not a JSON object",
            )
        problems = self._vocabulary.problems(record)
        if record.get("schema") not in (None, ReviewOutcome._SCHEMA_BY_ARTIFACT[name]):
            problems.append(f"{name} carries a {record.get('schema')!r} record")
        if problems:
            return RunRecord(
                run_id,
                created,
                conclusion,
                ReviewOutcome.SOURCE_UNREADABLE,
                record,
                "; ".join(problems),
            )
        return RunRecord(run_id, created, conclusion, source, record)

    def tabulate(self, limit: int) -> OutcomeTable:
        if limit < 1:
            raise ValueError("the number of runs to tabulate must be at least 1")
        runs = tuple(self.read(run) for run in self.list_runs(limit))
        read_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self._clock()))
        return OutcomeTable(
            repository=self._repository or "(the current repository)",
            workflow=self._workflow,
            limit=limit,
            read_at=read_at,
            runs=runs,
            vocabulary=self._vocabulary,
        )
