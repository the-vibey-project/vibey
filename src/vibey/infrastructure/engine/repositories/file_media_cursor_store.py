# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from uuid import UUID

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.infrastructure.engine.repositories.interfaces.file_media_cursor_store_interface import (
    FileMediaCursorStoreInterface,
)
from vibey.infrastructure.engine.services._tree import _Tree


class FileMediaCursorStore(FileMediaCursorStoreInterface):
    """Declared by ``application/interfaces/media.py::MediaCursorStore``."""

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def _tree(self, project_id: UUID) -> _Tree:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return _Tree(project.repo_path)

    async def load(
        self, project_id: UUID, cycle: int, modality: MediaModality
    ) -> Mapping[str, int]:
        raw = (await self._tree(project_id)).read(
            ".vibey", "runs", str(cycle), "visual", "media-cursors", f"{modality.value}.json"
        )
        if raw is None:
            return {}
        data = json.loads(raw)
        return {str(k): int(v) for k, v in data.items()}

    async def save(
        self, project_id: UUID, cycle: int, modality: MediaModality, state: Mapping[str, int]
    ) -> None:
        (await self._tree(project_id)).write(
            (json.dumps(dict(sorted(state.items())), indent=2) + "\n").encode(),
            ".vibey", "runs", str(cycle), "visual", "media-cursors", f"{modality.value}.json",
        )  # fmt: skip
