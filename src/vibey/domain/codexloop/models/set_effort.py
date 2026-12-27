# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.effort import Effort


@dataclass(frozen=True, slots=True)
class SetEffort:
    effort: Effort

    def to_dict(self) -> dict[str, object]:
        return {"kind": "set_effort", "effort": self.effort.value}
