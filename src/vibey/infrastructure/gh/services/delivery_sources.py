# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final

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
