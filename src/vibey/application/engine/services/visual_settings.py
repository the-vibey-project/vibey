# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.application.engine.models.failure import Failure
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_settings_interface import (
    VisualSettingsInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.visual_config import VisualConfig
from vibey.domain.engine.services.media_config import MediaConfig


class VisualSettings(VisualSettingsInterface):
    """The `[media]` and `[visual]` tables of a project's stored config."""

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def read(self, project_id: UUID) -> tuple[MediaConfig, VisualConfig] | Failure:
        project = await self._projects.get(project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        try:
            return MediaConfig.from_data(project.config), VisualConfig.from_data(project.config)
        except ConfigError as error:
            return Failure(FailureClass.WORK, f"unusable visual configuration: {error}")
