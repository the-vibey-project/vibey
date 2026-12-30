# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.infrastructure.engine.services.interfaces.local_endpoint_environment_interface import (
        LocalEndpointEnvironmentInterface,
    )


@runtime_checkable
class LocalEngineSettingsInterface(Protocol):
    """Which local engines are switched on for one project, and how each is configured."""

    def switch_for(self, engine_id: EngineId) -> str | None:
        """The variable that switches `engine_id` on, or None for an engine with no switch."""
        ...

    def on_by_default(self, engine_id: EngineId) -> bool:
        """Whether `engine_id` is on when neither its variable nor `[features]` sets it."""
        ...

    def enabled(self, engine_id: EngineId) -> bool:
        """The environment switch when it is set at all, else `[features]`, else the
        engine's own default (on for gptossloop, ADR-0064)."""
        ...

    @property
    def notices(self) -> tuple[str, ...]:
        """What the operator should hear about how their switches now read."""
        ...

    @property
    def enabled_engines(self) -> tuple[EngineId, ...]: ...

    def named(self, engine_id: EngineId) -> bool:
        """Whether `[engines].enabled`, or the VibeyProject `engines` list, names it."""
        ...

    @property
    def any_enabled(self) -> bool: ...

    @property
    def claudeloop_local(self) -> ClaudeloopLocalConfig:
        """Raises ConfigError for a table that fails validation."""
        ...

    def descriptor(self, engine_id: EngineId) -> Any: ...

    def descriptors(self) -> tuple[Any, ...]: ...

    def adapter(
        self, engine_id: EngineId, endpoint: LocalEndpointEnvironmentInterface
    ) -> EngineAdapterInterface: ...

    def adapters(
        self, endpoint: LocalEndpointEnvironmentInterface
    ) -> dict[EngineId, EngineAdapterInterface]: ...
