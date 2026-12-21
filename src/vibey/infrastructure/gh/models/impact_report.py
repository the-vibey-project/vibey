# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.infrastructure.gh.services.selection import Selection


@dataclass(frozen=True)
class ImpactReport:
    """What `cover-changed` found, in the form `--json` prints."""

    ok: bool
    uncovered: tuple[Mapping[str, object], ...] = ()
    checked: tuple[str, ...] = ()
    unmeasured: tuple[str, ...] = ()
    lines: int = 0
    branches: int = 0
    selection: Selection | None = None
    message: str = ""
    extra: Mapping[str, object] = field(default_factory=dict)
