# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from pathlib import Path

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.infrastructure.engine.services.interfaces.plan_writer_interface import (
    PlanWriterInterface,
)


class PlanWriter(PlanWriterInterface):
    """Materialize a runner's positional Markdown plan from a ``RunSpec``."""

    @staticmethod
    def plan_path(spec: RunSpec) -> Path:
        return spec.worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md"

    @staticmethod
    def write_plan(spec: RunSpec) -> Path:
        """Atomically replace the plan consumed by the concrete runner argv."""
        destination = PlanWriter.plan_path(spec)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".md.tmp")
        temporary.write_text(spec.prompt)
        os.replace(temporary, destination)
        return destination
