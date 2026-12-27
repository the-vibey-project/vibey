# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.effort import Effort
from vibey.domain.codexloop.services.interfaces.model_effort_profile_interface import (
    ModelEffortProfileInterface,
)


@dataclass(frozen=True, slots=True)
class ModelEffortProfile(ModelEffortProfileInterface):
    model: str
    effort: Effort

    @classmethod
    def low(cls, model: str) -> ModelEffortProfile:
        return cls(model=model, effort=Effort.LOW)

    @classmethod
    def medium(cls, model: str) -> ModelEffortProfile:
        return cls(model=model, effort=Effort.MEDIUM)

    @classmethod
    def high(cls, model: str) -> ModelEffortProfile:
        return cls(model=model, effort=Effort.HIGH)
