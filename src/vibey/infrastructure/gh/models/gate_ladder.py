# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.infrastructure.gh.models.gate_check import GateCheck
from vibey.infrastructure.gh.models.gate_level import GateLevel


@dataclass(frozen=True)
class GateLadder:
    """The declared ladder: levels from smallest to largest, their checks and triggers."""

    levels: tuple[GateLevel, ...]
    checks: Mapping[str, GateCheck]
    triggers: Mapping[str, str]
    test_shards: int = 1
    compatibility_shards: int = 1
