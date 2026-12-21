# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path
from uuid import UUID

from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout
from vibey.infrastructure.engine.services.interfaces.project_checkout_locator_interface import (
    ProjectCheckoutLocatorInterface,
)


class ProjectCheckoutLocator(ProjectCheckoutLocatorInterface):
    """Finds a project's checkout through the project store."""

    def __init__(self, projects: ProjectStoreInterface) -> None:
        self._projects = projects

    async def checkout(self, project_id: UUID) -> CheckoutViewInterface | None:
        project = await self._projects.get(project_id)
        if project is None or not Path(project.repo_path).is_dir():
            return None
        return FilesystemCheckout(Path(project.repo_path))
