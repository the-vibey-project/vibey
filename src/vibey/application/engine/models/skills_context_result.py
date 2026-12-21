# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillsContextResult:
    """A context-packet attempt, with raw task text deliberately absent."""

    mode: str
    status: str
    markdown: str
    provenance: Mapping[str, object]

    @property
    def should_inject(self) -> bool:
        return self.mode == "inject" and self.status == "ok" and bool(self.markdown)
