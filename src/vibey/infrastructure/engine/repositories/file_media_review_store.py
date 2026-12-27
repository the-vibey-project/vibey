# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from uuid import UUID

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.infrastructure.engine.repositories.interfaces.file_media_review_store_interface import (
    FileMediaReviewStoreInterface,
)
from vibey.infrastructure.engine.services._tree import _Tree
from vibey.infrastructure.engine.services.stores import Stores


class FileMediaReviewStore(FileMediaReviewStoreInterface):
    """Declared by ``application/interfaces/media.py::MediaReviewStore``.

    .vibey/runs/<cycle>/visual/review/<asset-id>/<revision>.json   one decision each
    .vibey/context/visual/previews/<name>.md                       gallery and previews
    .vibey/context/visual/visual-review.md                         the decisions, rendered
    """

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def _tree(self, project_id: UUID) -> _Tree:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return _Tree(project.repo_path)

    async def load_decision(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaDecisionRecord | None:
        raw = (await self._tree(project_id)).read(
            ".vibey", "runs", str(cycle), "visual", "review", Stores._name(asset_id, "asset id"),
            f"{revision}.json",
        )  # fmt: skip
        return None if raw is None else MediaDecisionRecord.from_data(json.loads(raw))

    async def save_decision(
        self, project_id: UUID, cycle: int, record: MediaDecisionRecord
    ) -> bool:
        existing = await self.load_decision(project_id, cycle, record.asset_id, record.revision)
        if existing is not None:
            if existing != record:
                raise ValueError(
                    f"revision {record.revision} of {record.asset_id} already has a decision; "
                    "a new one is a new revision"
                )
            return False
        (await self._tree(project_id)).write(
            (json.dumps(record.to_data(), indent=2) + "\n").encode(),
            ".vibey", "runs", str(cycle), "visual", "review", Stores._name(record.asset_id, "asset id"),
            f"{record.revision}.json",
        )  # fmt: skip
        return True

    async def write_preview(self, project_id: UUID, cycle: int, name: str, text: str) -> str:
        parts = (
            ".vibey",
            "context",
            "visual",
            "previews",
            f"{Stores._name(name, 'preview name')}.md",
        )
        (await self._tree(project_id)).write(text.encode(), *parts)
        return "/".join(parts)

    async def write_review(self, project_id: UUID, cycle: int, text: str) -> str:
        parts = (".vibey", "context", "visual", "visual-review.md")
        (await self._tree(project_id)).write(text.encode(), *parts)
        return "/".join(parts)
