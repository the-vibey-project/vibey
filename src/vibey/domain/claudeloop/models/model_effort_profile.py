# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.model_profile_support import ModelProfileSupport


@dataclass(frozen=True, slots=True)
class ModelEffortProfile:
    model: str
    effort: ModelProfileSupport.EffortLevel
    preset: ModelProfileSupport.PresetName | None = None
