# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.web_tool_settings import WebToolSettings


@runtime_checkable
class WebToolTrustInterface(Protocol):
    """The person's `[web]` grants; a project's only narrows it."""

    def merge(
        self, user: WebToolSettings, project: WebToolSettings, project_keys: frozenset[str]
    ) -> WebToolSettings:
        """`user`, narrowed by each key the project named (`project_keys`), never widened."""
        ...
