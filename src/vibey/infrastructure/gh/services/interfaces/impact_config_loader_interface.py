# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ImpactConfigLoader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.impact_config import ImpactConfig


@runtime_checkable
class ImpactConfigLoaderInterface(Protocol):
    @classmethod
    def load(cls, path: Path) -> ImpactConfig: ...

    @classmethod
    def parse(cls, declared: Mapping[str, Any]) -> ImpactConfig:
        """Refuses an unknown table or key: a typo in `full` would otherwise weaken the policy without a word."""
        ...
