# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BuildBrief` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.design_spec_interface import DesignSpecInterface


@runtime_checkable
class BuildBriefInterface(Protocol):
    @staticmethod
    def render_work_item_brief(
        spec: DesignSpecInterface | None, payload: Mapping[str, object]
    ) -> str:
        """The brief for one work item, or "" when there is nothing to say."""
        ...
