# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production configuration repository factory."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.repositories.enhanced_config_repository import (
    EnhancedConfigRepository,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_factory_interface import (
    EnhancedConfigRepositoryFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_interface import (
    EnhancedConfigRepositoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.secrets_repository_interface import (
    SecretsRepositoryInterface,
)


class EnhancedConfigRepositoryFactory(EnhancedConfigRepositoryFactoryInterface):
    def create(
        self,
        app_config_connection_string: str | None,
        secrets_repository: SecretsRepositoryInterface | None,
        auto_load_to_environ: bool,
    ) -> EnhancedConfigRepositoryInterface:
        return EnhancedConfigRepository.create_enhanced_config_repository(
            app_config_connection_string=app_config_connection_string,
            secrets_repository=secrets_repository,
            auto_load_to_environ=auto_load_to_environ,
        )
