# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Cycle-scoped JSON persistence and final context publication for DESIGN specs."""

import json
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from vibey.application.engine.services.design_spec_support import DesignSpecSupport
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.constraint import Constraint
from vibey.domain.engine.models.constraint_kind import ConstraintKind
from vibey.domain.engine.models.non_functional_requirement import NonFunctionalRequirement
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.research_gap import ResearchGap
from vibey.infrastructure.engine.repositories.interfaces.file_design_spec_repository_interface import (
    FileDesignSpecRepositoryInterface,
)
from vibey.infrastructure.engine.services.context_writer import ContextWriter


class FileDesignSpecRepository(FileDesignSpecRepositoryInterface):
    def __init__(self, projects: ProjectRepositoryInterface) -> None:
        self._projects = projects

    async def _path(self, project_id: UUID, cycle: int) -> Path:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return project.repo_path / ".vibey" / "runs" / str(cycle) / "design" / "spec.json"

    async def save(self, project_id: UUID, cycle: int, spec: DesignSpec) -> None:
        path = await self._path(project_id, cycle)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(spec), indent=2) + "\n")

    async def load(self, project_id: UUID, cycle: int) -> DesignSpec | None:
        path = await self._path(project_id, cycle)
        if not path.exists():
            return None
        raw = json.loads(path.read_text())
        return DesignSpec(
            objective=str(raw["objective"]),
            constraints=tuple(
                Constraint(str(item["text"]), ConstraintKind(str(item["kind"])))
                for item in raw["constraints"]
            ),
            non_goals=tuple(str(item) for item in raw["non_goals"]),
            criteria=tuple(AcceptanceCriterion(**item) for item in raw["criteria"]),
            nfrs=tuple(NonFunctionalRequirement(**item) for item in raw["nfrs"]),
            walking_skeleton=str(raw["walking_skeleton"]),
            # Absent from a spec saved before gaps were recorded: that spec had none.
            research_gaps=tuple(
                ResearchGap(topic=str(item["topic"]), reason=str(item["reason"]))
                for item in raw.get("research_gaps", [])
            ),
        )

    async def publish(self, project_id: UUID, cycle: int, spec: DesignSpec) -> None:
        path = await self._path(project_id, cycle)
        repo_path = path.parents[4]
        ContextWriter.write_context_artifacts(
            repo_path, DesignSpecSupport.render_design_artifacts(spec)
        )
