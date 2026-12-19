# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where media evidence lives: records and cursors under the run folder, files under the
visual context (plan section 14.5), written without ever following a link.

    .vibey/runs/<cycle>/visual/media/<asset-id>/<revision>.json     the asset record
    .vibey/runs/<cycle>/visual/media-cursors/<modality>.json        the per-modality cursor
    .vibey/context/visual/assets/<asset-id>/<revision>/<file>       the accepted bytes
"""

import errno
import json
import os
import re
import stat
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import cast
from uuid import UUID

from vibey.application.interfaces.projects import ProjectStore
from vibey.domain.media import MediaArtifact, MediaAssetRecord
from vibey.domain.visual import MediaModality
from vibey.infrastructure.engines.worktree_files import UntrustedPathError

_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_EXTENSION = re.compile(r"[a-z0-9]{1,8}")


class _Tree:
    """Reads and writes below one root, refusing a link on any path component."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _locate(self, parts: tuple[str, ...], *, create: bool) -> Path | None:
        current = self._root
        for part in parts[:-1]:
            current = current / part
            try:
                mode = os.lstat(current).st_mode
            except FileNotFoundError:
                if not create:
                    return None
                current.mkdir(mode=0o755)
                continue
            if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
                raise UntrustedPathError(f"{current} is a link or not a directory")
        return current / parts[-1]

    def read(self, *parts: str) -> bytes | None:
        path = self._locate(parts, create=False)
        if path is None:
            return None
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
        except FileNotFoundError:
            return None
        except OSError as error:
            if error.errno == errno.ELOOP:
                raise UntrustedPathError(f"{path} is a link") from None
            raise
        with os.fdopen(descriptor, "rb") as handle:
            return handle.read()

    def write(self, data: bytes, *parts: str) -> None:
        path = cast(Path, self._locate(parts, create=True))  # create=True always yields a path
        descriptor, temp = tempfile.mkstemp(dir=path.parent, prefix=".media-")
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
            os.replace(temp, path)
        except BaseException:
            Path(temp).unlink(missing_ok=True)
            raise


def _name(value: str, what: str) -> str:
    if not _SAFE_NAME.fullmatch(value) or ".." in value:
        raise ValueError(f"{what} {value!r} is not a safe file name")
    return value


class FileMediaAssetStore:
    """Declared by ``application/interfaces/media.py::MediaAssetStore``."""

    def __init__(self, projects: ProjectStore) -> None:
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
            ".vibey", "runs", str(cycle), "visual", "media", _name(asset_id, "asset id"),
            f"{revision}.json",
        )  # fmt: skip
        if raw is None:
            return None
        return MediaAssetRecord.from_data(json.loads(raw))

    async def save(self, project_id: UUID, cycle: int, record: MediaAssetRecord) -> None:
        _Tree(await self._repo(project_id)).write(
            (json.dumps(record.to_data(), indent=2) + "\n").encode(),
            ".vibey", "runs", str(cycle), "visual", "media", _name(record.asset_id, "asset id"),
            f"{record.revision}.json",
        )  # fmt: skip

    async def write_artifact(
        self, project_id: UUID, cycle: int, revision: int, artifact: MediaArtifact
    ) -> str:
        extension = artifact.output_format.lower()
        if not _EXTENSION.fullmatch(extension):
            raise ValueError(f"output format {artifact.output_format!r} is not a file extension")
        asset = _name(artifact.asset_id, "asset id")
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


class FileMediaCursorStore:
    """Declared by ``application/interfaces/media.py::MediaCursorStore``."""

    def __init__(self, projects: ProjectStore) -> None:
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
