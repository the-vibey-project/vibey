# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `ForgeStepCommand` (vibey ADR-0016)."""

from __future__ import annotations

import argparse
from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipeline_steps_interface import (
    GitHubPipelineStepsInterface,
)


@runtime_checkable
class ForgeStepCommandInterface(Protocol):
    """Runs one of the `vibey-gh forge` verbs for checks, runs, refs, files and settings."""

    def run_neutral(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        """Run a verb every forge adapter answers; the exit status."""
        ...

    def run_steps(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        """Run a verb only GitHub answers; the exit status."""
        ...
