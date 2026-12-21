# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.prompt_timing import PromptTiming


@dataclass(frozen=True, slots=True)
class Prompt:
    text: str
    timing: PromptTiming

    def to_dict(self) -> dict[str, object]:
        return {"kind": "prompt", "text": self.text, "timing": self.timing.value}
