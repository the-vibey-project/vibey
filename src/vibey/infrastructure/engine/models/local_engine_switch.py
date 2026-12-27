# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class LocalEngineSwitch:
    """One local engine's feature switch: a `[features]` key, its environment name, and
    whether the engine is on when neither sets it (ADR-0064)."""

    engine_id: EngineId
    feature_key: str
    on_by_default: bool = False

    @property
    def env_var(self) -> str:
        return f"VIBEY_FEATURE_{self.feature_key.upper()}"
