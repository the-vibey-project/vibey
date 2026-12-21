# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConfigLoader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.services.interfaces.engine_dispatch_config_loader_interface import (
        EngineDispatchConfigLoaderInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.environment_config_loader_interface import (
        EnvironmentConfigLoaderInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.queue_config_loader_interface import (
        QueueConfigLoaderInterface,
    )


@runtime_checkable
class ConfigLoaderInterface(Protocol):
    @staticmethod
    def apply_env_overrides(
        data: dict[str, Any],
        environ: Mapping[str, str] = ...,
        *,
        variables: tuple[tuple[str, str, str, type], ...] | None = ...,
    ) -> dict[str, Any]:
        """Overlay surface, `[queue.reap]`, `[queue.defect]`, `[design.research]` and `[engines]` dispatch and `[telemetry]` cap environment variables onto parsed TOML data, in place. A dotted table name is a nested table. `variables` narrows the overlay to those entries."""
        ...

    @staticmethod
    def load_config_from_path(path: Path, environ: Mapping[str, str] = ...) -> VibeyConfig: ...

    @staticmethod
    def load_config_from_environment(environ: Mapping[str, str] = ...) -> VibeyConfig:
        """The configuration the environment alone declares: no vibey.toml has to exist."""
        ...

    @staticmethod
    def load_runtime_config_from_path(path: Path) -> dict[str, object]:
        """Load the opt-in runtime tables copied into a project's stored config."""
        ...

    @classmethod
    def queue_config(cls) -> QueueConfigLoaderInterface: ...

    @classmethod
    def environment_config(cls) -> EnvironmentConfigLoaderInterface: ...

    @classmethod
    def engine_dispatch_config(cls) -> EngineDispatchConfigLoaderInterface: ...
