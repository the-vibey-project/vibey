# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.services.model_profile_support import ModelProfileSupport


@dataclass(frozen=True, slots=True)
class SetPresetCommand:
    """Apply a low/medium/high preset at the next turn boundary."""

    preset: str

    def __post_init__(self) -> None:
        ModelProfileSupport.parse_preset(self.preset)
