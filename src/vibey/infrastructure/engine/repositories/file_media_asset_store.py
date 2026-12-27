# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from pathlib import Path
from uuid import UUID

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.infrastructure.engine.repositories.interfaces.file_media_asset_store_interface import (
    FileMediaAssetStoreInterface,
)
from vibey.infrastructure.engine.services._tree import _Tree
from vibey.infrastructure.engine.services.stores import Stores


class FileMediaAssetStore(FileMediaAssetStoreInterface):
    """Declared by ``application/interfaces/media.py::MediaAssetStore``."""

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def _repo(self, project_id: UUID) -> Path:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return project.repo_path

    async def load(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaAssetRecord | None:
        raw = _Tree(await self._repo(project_id)).read(
            ".vibey", "runs", str(cycle), "visual", "media", Stores._name(asset_id, "asset id"),
            f"{revision}.json",
        )  # fmt: skip
        if raw is None:
            return None
        return MediaAssetRecord.from_data(json.loads(raw))

    async def save(self, project_id: UUID, cycle: int, record: MediaAssetRecord) -> None:
        _Tree(await self._repo(project_id)).write(
            (json.dumps(record.to_data(), indent=2) + "\n").encode(),
            ".vibey", "runs", str(cycle), "visual", "media", Stores._name(record.asset_id, "asset id"),
            f"{record.revision}.json",
        )  # fmt: skip

    async def latest(self, project_id: UUID, cycle: int, asset_id: str) -> MediaAssetRecord | None:
        names = _Tree(await self._repo(project_id)).names(
            ".vibey", "runs", str(cycle), "visual", "media", Stores._name(asset_id, "asset id")
        )
        revisions = [int(n[:-5]) for n in names if Stores._REVISION_FILE.fullmatch(n)]
        if not revisions:
            return None
        return await self.load(project_id, cycle, asset_id, max(revisions))

    async def write_artifact(
        self, project_id: UUID, cycle: int, revision: int, artifact: MediaArtifact
    ) -> str:
        extension = artifact.output_format.lower()
        if not Stores._EXTENSION.fullmatch(extension):
            raise ValueError(f"output format {artifact.output_format!r} is not a file extension")
        asset = Stores._name(artifact.asset_id, "asset id")
        parts = (
            ".vibey",
            "context",
            "visual",
            "assets",
            asset,
            str(revision),
            f"{asset}.{extension}",
        )
        tree = _Tree(await self._repo(project_id))
        existing = tree.read(*parts)
        if existing is not None:
            if existing != artifact.content:
                raise FileExistsError(
                    f"revision {revision} of {asset} already holds different bytes; "
                    "a regeneration is a new revision"
                )
            return "/".join(parts)
        tree.write(artifact.content, *parts)
        return "/".join(parts)
