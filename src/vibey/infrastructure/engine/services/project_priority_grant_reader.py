# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.priority_grant import PriorityGrant
from vibey.infrastructure.engine.models.queue_priority_grant import QueuePriorityGrant
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.interfaces.project_priority_grant_reader_interface import (
    ProjectPriorityGrantReaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.queue_config_loader_interface import (
    QueueConfigLoaderInterface,
)


class ProjectPriorityGrantReader(ProjectPriorityGrantReaderInterface):
    """Reads a project's grant from `<repo_path>/vibey.toml`."""

    def __init__(self, loader: QueueConfigLoaderInterface = ConfigLoader.queue_config()) -> None:
        self._loader = loader

    def read(self, project: ProjectRecord) -> PriorityGrant:
        root = Path(project.repo_path)
        anchor = root / QueuePriorityGrant.CONFIG_NAME
        owner = self._owner(anchor)
        if owner is None:
            owner = self._owner(root)
        declared = self._loader.load(anchor).priority.sources
        return PriorityGrant(declared, owner_uid=owner, anchor=str(anchor))

    @staticmethod
    def _owner(path: Path) -> int | None:
        """The uid owning `path`; None when nothing is there, which admits nobody. A
        path that is there and cannot be examined is an error, never "nobody": the
        grant is then unknown, and an unknown grant refuses (10.f)."""
        try:
            return path.stat().st_uid
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise ConfigError(str(path), f"cannot be read: {exc}") from exc
