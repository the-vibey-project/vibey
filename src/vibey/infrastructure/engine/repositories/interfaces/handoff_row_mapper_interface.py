# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HandoffRowMapper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HandoffRowMapperInterface(Protocol):
    def read(self, row: Mapping[str, Any]) -> dict[str, object]:
        """The row's columns as plain values, the JSON ones decoded."""
        ...
