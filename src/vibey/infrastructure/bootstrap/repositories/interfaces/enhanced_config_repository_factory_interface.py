# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the configuration repository the application bootstrap loads."""

from __future__ import annotations

from typing import Protocol

from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_interface import (
    EnhancedConfigRepositoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.secrets_repository_interface import (
    SecretsRepositoryInterface,
)


class EnhancedConfigRepositoryFactoryInterface(Protocol):
    def create(
        self,
        app_config_connection_string: str | None,
        secrets_repository: SecretsRepositoryInterface | None,
        auto_load_to_environ: bool,
    ) -> EnhancedConfigRepositoryInterface: ...
