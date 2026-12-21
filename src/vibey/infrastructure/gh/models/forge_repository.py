# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.forge_kind import ForgeKind


@dataclass(frozen=True)
class ForgeRepository:
    """One repository on one forge. `owner` is the whole namespace, so a GitLab project in
    a nested group is `group/subgroup`, and `full_name` is what every forge's client takes."""

    kind: ForgeKind
    host: str
    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"
