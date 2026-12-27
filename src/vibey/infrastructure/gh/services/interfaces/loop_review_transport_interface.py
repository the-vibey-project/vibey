# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
    ReviewTransportInterface,
)


@runtime_checkable
class LoopReviewTransportInterface(ReviewTransportInterface, Protocol):
    """A review asked through sovereignloop's queue rather than of Ollama directly."""

    def unavailable_reason(self, model: str) -> str | None:
        """Why nothing on the loop can answer for `model`, or None when something can."""
        ...
