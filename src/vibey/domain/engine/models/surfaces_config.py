# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class SurfacesConfig:
    """`[surfaces]`: settings every sovereign surface adapter shares."""

    adapter_timeout_seconds: int = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "SurfacesConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        low, high = Config.SURFACE_ADAPTER_TIMEOUT_BOUNDS
        timeout = table.get(
            "adapter_timeout_seconds", Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS
        )
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not low <= timeout <= high:
            raise ConfigError(
                f"{path}.adapter_timeout_seconds", f"must be an integer from {low} to {high}"
            )
        return cls(adapter_timeout_seconds=timeout)
