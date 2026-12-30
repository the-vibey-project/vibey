# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresProjectConfigStore` offers: its port."""

from typing import Protocol

from vibey.application.engine.services.interfaces.project_config_store_interface import (
    ProjectConfigStoreInterface,
)


class PostgresProjectConfigStoreInterface(ProjectConfigStoreInterface, Protocol):
    """The port, unchanged."""
