# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the child environment's policy. Interfaces declare; they never consume."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class HarnessChildEnvironmentInterface(Protocol):
    def build(
        self,
        *,
        instance_environ: Mapping[str, str],
        request_env: Sequence[tuple[str, str]],
        run_id: UUID,
        coverage_file: Path,
    ) -> dict[str, str]:
        """The whole environment of the run's child."""
        ...
