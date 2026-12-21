# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WebResearch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.web_evidence import WebEvidence


@runtime_checkable
class WebResearchInterface(Protocol):
    def query_for(self, topic: str, context: str) -> str: ...

    def research(self, topic: str, context: str) -> WebEvidence | None:
        """Evidence for `topic` about `context`, or None when nothing usable was found."""
        ...
