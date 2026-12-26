# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory telemetry and configuration-repository factory for `ApplicationBootstrap`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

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
from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
    TelemetryManagerInterface,
)


class InMemoryTelemetryManager(TelemetryManagerInterface):
    """Records what it was asked. `upgrade` is what `try_upgrade_from_config` answers;
    `upgrade_tracer` is the tracer that upgrade leaves behind."""

    def __init__(
        self, *, tracer: Any = None, upgrade: bool = False, upgrade_tracer: Any = None
    ) -> None:
        self.tracer = tracer
        self.upgrade = upgrade
        self.upgrade_tracer = upgrade_tracer
        self.configurations: list[str | None] = []
        self.upgrades: list[EnhancedConfigRepositoryInterface] = []
        self.events: list[tuple[str, tuple[Any, ...]]] = []

    def configure(
        self, connection_string: str | None = None, allow_reconfigure: bool = False
    ) -> bool:
        self.configurations.append(connection_string)
        return True

    def try_upgrade_from_config(self, config_repository: EnhancedConfigRepositoryInterface) -> bool:
        self.upgrades.append(config_repository)
        if self.upgrade_tracer is not None:
            self.tracer = self.upgrade_tracer
        return self.upgrade

    def get_tracer(self) -> Any:
        return self.tracer

    def create_span(self, name: str, attributes: dict[str, Any] | None = None) -> Any:
        self.events.append(("span", (name, attributes)))
        return None

    def log_email_processing_start(
        self, message_id: str | None = None, user_email: str | None = None
    ) -> None:
        self.events.append(("email_start", (message_id, user_email)))

    def log_email_processing_success(
        self, message_id: str, user_email: str, processing_time_ms: int
    ) -> None:
        self.events.append(("email_success", (message_id, user_email, processing_time_ms)))

    def log_email_processing_error(
        self, error: str, message_id: str | None = None, user_email: str | None = None
    ) -> None:
        self.events.append(("email_error", (error, message_id, user_email)))

    def log_queue_message_received(self, queue_name: str, message_id: str) -> None:
        self.events.append(("queue_message", (queue_name, message_id)))

    def log_storage_operation(
        self, operation: str, container: str, blob_name: str, success: bool
    ) -> None:
        self.events.append(("storage", (operation, container, blob_name, success)))


@dataclass(frozen=True)
class ConfigRepositoryRequest:
    app_config_connection_string: str | None
    secrets_repository: SecretsRepositoryInterface | None
    auto_load_to_environ: bool


@dataclass
class ScriptedConfigRepositoryFactory(EnhancedConfigRepositoryFactoryInterface):
    """Hands back `repository` (an empty local one by default), or raises `failing`.
    Every call is recorded in `requests`."""

    repository: EnhancedConfigRepositoryInterface | None = None
    failing: Exception | None = None
    requests: list[ConfigRepositoryRequest] = field(default_factory=list)

    def create(
        self,
        app_config_connection_string: str | None,
        secrets_repository: SecretsRepositoryInterface | None,
        auto_load_to_environ: bool,
    ) -> EnhancedConfigRepositoryInterface:
        self.requests.append(
            ConfigRepositoryRequest(
                app_config_connection_string, secrets_repository, auto_load_to_environ
            )
        )
        if self.failing is not None:
            raise self.failing
        if self.repository is None:
            self.repository = EnhancedConfigRepository()
        return self.repository
