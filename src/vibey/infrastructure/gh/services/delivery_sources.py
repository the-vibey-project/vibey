# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation
from vibey.infrastructure.gh.services.interfaces.delivery_sources_interface import (
    DeliverySourcesInterface,
)

type GitRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


class DeliverySources(DeliverySourcesInterface):
    """Source adapters for the continuous delivery forecast.

    The reader deliberately keeps a failed source call as a problem on the
    snapshot.  An empty GitHub answer and an unreachable GitHub answer are not the
    same observation, and the forecast must not turn the latter into a confident
    zero-work result.
    """

    _ISSUE_FIELDS: Final = "number,state,labels"

    _PR_FIELDS: Final = "number,state,mergedAt,labels"

    @staticmethod
    def _run_git(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)

    @staticmethod
    def _integer(value: object) -> int | None:
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    @staticmethod
    def _optional_text(value: object) -> str | None:
        return value if isinstance(value, str) else None

    @staticmethod
    def _labels(value: object) -> tuple[str, ...]:
        if not isinstance(value, list):
            return ()
        return tuple(
            str(item.get("name"))
            for item in value
            if isinstance(item, Mapping) and isinstance(item.get("name"), str)
        )

    @staticmethod
    def issues(value: list[Any]) -> tuple[IssueObservation, ...]:
        return tuple(
            IssueObservation(
                number=number,
                state=str(row.get("state", "")),
                is_pull_request=isinstance(row.get("pullRequest"), Mapping),
                labels=DeliverySources._labels(row.get("labels")),
            )
            for row in value
            if isinstance(row, Mapping)
            and (number := DeliverySources._integer(row.get("number"))) is not None
        )

    @staticmethod
    def pull_requests(value: list[Any]) -> tuple[PullRequestObservation, ...]:
        return tuple(
            PullRequestObservation(
                number=number,
                state=str(row.get("state", "")),
                merged_at=DeliverySources._optional_text(row.get("mergedAt")),
                labels=DeliverySources._labels(row.get("labels")),
            )
            for row in value
            if isinstance(row, Mapping)
            and (number := DeliverySources._integer(row.get("number"))) is not None
        )
