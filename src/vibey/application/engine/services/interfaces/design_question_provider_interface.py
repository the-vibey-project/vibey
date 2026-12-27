# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.application.engine.models.design_stage import DesignStage


@runtime_checkable
class DesignQuestionProviderInterface(Protocol):
    async def batch(self, stage: DesignStage, prior_events: Sequence[DesignEvent]) -> Any: ...
