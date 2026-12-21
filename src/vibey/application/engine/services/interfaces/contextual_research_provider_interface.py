# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.research_result import ResearchResult


@runtime_checkable
class ContextualResearchProviderInterface(Protocol):
    """A research provider that is also told what the project is about (a web search needs
    more than a topic label). A provider without it is called with the topic alone."""

    async def research_with_context(self, topic: str, context: str) -> ResearchResult: ...
