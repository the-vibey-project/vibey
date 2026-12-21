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

from vibey.application.engine.interfaces.projects import ProjectStore
from vibey.domain.engine.media import MediaArtifact, MediaAssetRecord
from vibey.domain.engine.visual import MediaModality
from vibey.domain.engine.visual_review import MediaDecisionRecord
from vibey.infrastructure.engine.engines.worktree_files import UntrustedPathError

_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_EXTENSION = re.compile(r"[a-z0-9]{1,8}")
_REVISION_FILE = re.compile(r"[0-9]{1,9}\.json")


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

    def names(self, *parts: str) -> tuple[str, ...]:
        """The entries of one directory, or none when it does not exist. A link on the way
        is refused, like everywhere else in this tree."""
        directory = self._locate(parts, create=False)
        if directory is None:
            return ()
        try:
            mode = os.lstat(directory).st_mode
        except FileNotFoundError:
            return ()
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise UntrustedPathError(f"{directory} is a link or not a directory")
        return tuple(sorted(os.listdir(directory)))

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

    async def latest(self, project_id: UUID, cycle: int, asset_id: str) -> MediaAssetRecord | None:
        names = _Tree(await self._repo(project_id)).names(
            ".vibey", "runs", str(cycle), "visual", "media", _name(asset_id, "asset id")
        )
        revisions = [int(n[:-5]) for n in names if _REVISION_FILE.fullmatch(n)]
        if not revisions:
            return None
        return await self.load(project_id, cycle, asset_id, max(revisions))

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


class FileMediaPromptStore:
    """Declared by ``application/interfaces/media.py::MediaPromptStore``.

    .vibey/runs/<cycle>/visual/prompts/<asset-id>/<revision>.txt   each revision's prompt
    .vibey/context/visual/prompts/<asset-id>.md                    every revision, in order
    """

    def __init__(self, projects: ProjectStore) -> None:
        self._projects = projects

    async def _tree(self, project_id: UUID) -> _Tree:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return _Tree(project.repo_path)

    async def load(self, project_id: UUID, cycle: int, asset_id: str, revision: int) -> str | None:
        raw = (await self._tree(project_id)).read(
            ".vibey", "runs", str(cycle), "visual", "prompts", _name(asset_id, "asset id"),
            f"{revision}.txt",
        )  # fmt: skip
        return None if raw is None else raw.decode()

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str:
        asset = _name(asset_id, "asset id")
        tree = await self._tree(project_id)
        parts = (".vibey", "runs", str(cycle), "visual", "prompts", asset, f"{revision}.txt")
        existing = tree.read(*parts)
        if existing is not None and existing.decode() != prompt:
            raise ValueError(f"revision {revision} of {asset} already has a different prompt")
        if existing is None:
            tree.write(prompt.encode(), *parts)
        sections = [f"# Prompt for {asset}\n"]
        for number in range(1, revision + 1):
            text = await self.load(project_id, cycle, asset, number)
            if text is not None:
                sections.append(f"## Revision {number}\n\n{text}\n")
        published = (".vibey", "context", "visual", "prompts", f"{asset}.md")
        tree.write("\n".join(sections).encode(), *published)
        return "/".join(published)


class FileMediaReviewStore:
    """Declared by ``application/interfaces/media.py::MediaReviewStore``.

    .vibey/runs/<cycle>/visual/review/<asset-id>/<revision>.json   one decision each
    .vibey/context/visual/previews/<name>.md                       gallery and previews
    .vibey/context/visual/visual-review.md                         the decisions, rendered
    """

    def __init__(self, projects: ProjectStore) -> None:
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
            ".vibey", "runs", str(cycle), "visual", "review", _name(asset_id, "asset id"),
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
            ".vibey", "runs", str(cycle), "visual", "review", _name(record.asset_id, "asset id"),
            f"{record.revision}.json",
        )  # fmt: skip
        return True

    async def write_preview(self, project_id: UUID, cycle: int, name: str, text: str) -> str:
        parts = (".vibey", "context", "visual", "previews", f"{_name(name, 'preview name')}.md")
        (await self._tree(project_id)).write(text.encode(), *parts)
        return "/".join(parts)

    async def write_review(self, project_id: UUID, cycle: int, text: str) -> str:
        parts = (".vibey", "context", "visual", "visual-review.md")
        (await self._tree(project_id)).write(text.encode(), *parts)
        return "/".join(parts)
