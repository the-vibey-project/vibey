# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MediaConfigInterface(Protocol):
    def weight_of(self, provider_id: str) -> int:
        """The declared weight of a provider; zero for one nobody declared."""
        ...

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> MediaConfigInterface: ...
