# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.web_page import WebPage
    from vibey.domain.engine.models.web_target import WebTarget
    from vibey.domain.engine.models.web_tool_settings import WebToolSettings


@runtime_checkable
class WebFetchPortInterface(Protocol):
    """A guarded fetch of one page: connects only to checked public addresses."""

    async def fetch(
        self, target: WebTarget, settings: WebToolSettings, reached: list[str] | None = ...
    ) -> WebPage:
        """The page, or `WebToolRefused` / `WebToolFailed` carrying the hosts reached. Each host
        is added to `reached`, when given, as the fetch reaches it, so the caller knows where the
        fetch went whatever fails afterwards."""
        ...
