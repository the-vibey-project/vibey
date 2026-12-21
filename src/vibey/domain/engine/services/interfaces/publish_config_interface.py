# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PublishConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PublishConfigInterface(Protocol):
    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> PublishConfigInterface:
        """Read `[publish]` from a whole parsed document or a project's stored config."""
        ...
