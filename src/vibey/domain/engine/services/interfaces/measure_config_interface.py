# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasureConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MeasureConfigInterface(Protocol):
    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> MeasureConfigInterface:
        """Read `[measure]` from a whole parsed document."""
        ...

    @property
    def fleet_project_id(self) -> UUID:
        """The project whose ledger holds what belongs to no delivery."""
        ...
