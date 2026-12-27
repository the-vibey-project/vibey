# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResourceMutateCommand:
    """Generic mid-run resource mutation (attach, skill, plugin, …)."""

    action: str  # add|rm|set
    kind: str  # attachment|folder|skill|plugin|connector|github|memory|artifact
    value: str
    name: str | None = None

    def __post_init__(self) -> None:
        if self.action not in {"add", "rm", "set"}:
            raise ValueError(f"invalid resource action {self.action!r}")
        if not self.kind.strip():
            raise ValueError("resource kind must not be blank")
        if not self.value.strip() and self.action != "rm":
            raise ValueError("resource value must not be blank")
