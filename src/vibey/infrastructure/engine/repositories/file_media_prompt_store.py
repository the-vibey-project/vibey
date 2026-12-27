# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.file_media_prompt_store_interface import (
    FileMediaPromptStoreInterface,
)
from vibey.infrastructure.engine.services._tree import _Tree
from vibey.infrastructure.engine.services.stores import Stores


class FileMediaPromptStore(FileMediaPromptStoreInterface):
    """Declared by ``application/interfaces/media.py::MediaPromptStore``.

    .vibey/runs/<cycle>/visual/prompts/<asset-id>/<revision>.txt   each revision's prompt
    .vibey/context/visual/prompts/<asset-id>.md                    every revision, in order
    """

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def _tree(self, project_id: UUID) -> _Tree:
        project = await self._projects.get(project_id)
        if project is None:
            raise LookupError(f"unknown project {project_id}")
        return _Tree(project.repo_path)

    async def load(self, project_id: UUID, cycle: int, asset_id: str, revision: int) -> str | None:
        raw = (await self._tree(project_id)).read(
            ".vibey", "runs", str(cycle), "visual", "prompts", Stores._name(asset_id, "asset id"),
            f"{revision}.txt",
        )  # fmt: skip
        return None if raw is None else raw.decode()

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str:
        asset = Stores._name(asset_id, "asset id")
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
