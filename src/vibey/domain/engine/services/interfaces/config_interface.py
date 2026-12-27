# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Config` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.otlp_config import OtlpConfig
    from vibey.domain.engine.models.vibey_config import VibeyConfig


@runtime_checkable
class ConfigInterface(Protocol):
    @staticmethod
    def parse_toml_string(text: str) -> dict[str, Any]: ...

    @staticmethod
    def parse_otlp_config(telemetry: dict[str, Any]) -> OtlpConfig:
        """`[telemetry.otlp]` out of a `[telemetry]` table (the person's own file reads it this way, because a project's file is not trusted with it; see `vibey.bootstrap.engine.services.bootstrap_support`)."""
        ...

    @staticmethod
    def parse_config(data: dict[str, Any]) -> VibeyConfig:
        """Validate an already-parsed TOML dict and build a VibeyConfig."""
        ...

    @staticmethod
    def load_config_from_string(text: str) -> VibeyConfig: ...
