# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The REVIEW phase's ports: findings from a script, artifacts written as production writes them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from uuid import UUID

from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.infrastructure.engine.services.file_review_artifact_writer import (
    FileReviewArtifactWriter,
)


class ScriptedAutomatedReviewRunner:
    """Implements `AutomatedReviewRunnerInterface`: a cycle's scripted findings, else `default`."""

    def __init__(
        self,
        findings: Mapping[tuple[UUID, int], tuple[AutomatedFinding, ...]] | None = None,
        *,
        default: tuple[AutomatedFinding, ...] = (),
    ) -> None:
        self._findings = dict(findings or {})
        self._default = default
        self.runs: list[tuple[UUID, int]] = []

    async def run_automated_reviews(
        self, project_id: UUID, cycle: int
    ) -> tuple[AutomatedFinding, ...]:
        self.runs.append((project_id, cycle))
        return self._findings.get((project_id, cycle), self._default)


class InMemoryReviewArtifactWriter:
    """Implements `ReviewArtifactWriterInterface` over the projects in memory.

    The files are the real writer's, so paths and modes cannot drift from production; this
    records what it was asked to write.
    """

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._writer = FileReviewArtifactWriter(projects)
        self.written: list[tuple[UUID, int, dict[str, str], tuple[str, ...]]] = []

    @property
    def files(self) -> dict[str, str]:
        """Every artifact by name, the last write winning."""
        return {name: text for _, _, batch, _ in self.written for name, text in batch.items()}

    @property
    def executables(self) -> list[str]:
        return [name for _, _, _, names in self.written for name in names]

    async def write_review_artifacts(
        self,
        project_id: UUID,
        cycle: int,
        artifacts: Mapping[str, str],
        *,
        executable: Sequence[str] = (),
    ) -> Mapping[str, Path]:
        paths = await self._writer.write_review_artifacts(
            project_id, cycle, artifacts, executable=executable
        )
        self.written.append((project_id, cycle, dict(artifacts), tuple(executable)))
        return paths
