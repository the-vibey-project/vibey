# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.services.interfaces.model_aliases_interface import (
    ModelAliasesInterface,
)
from vibey.domain.claudeloop.services.model_profile_support import ModelProfileSupport


@dataclass(frozen=True, slots=True)
class ModelAliases(ModelAliasesInterface):
    low: str = ModelProfileSupport.DEFAULT_MODEL_LOW
    medium: str = ModelProfileSupport.DEFAULT_MODEL_MEDIUM
    high: str = ModelProfileSupport.DEFAULT_MODEL_HIGH

    def resolve_alias(self, name: str) -> str | None:
        key = name.strip().lower()
        if key == "low":
            return self.low
        if key == "medium":
            return self.medium
        if key == "high":
            return self.high
        return None

    def preset_for_model(self, model: str) -> ModelProfileSupport.PresetName | None:
        if model == self.low:
            return "low"
        if model == self.medium:
            return "medium"
        if model == self.high:
            return "high"
        return None
