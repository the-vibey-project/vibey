# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ScriptedWorkPlanProducer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.checkout_view_interface import (
        CheckoutViewInterface,
    )
    from vibey.domain.engine.models.work_item import WorkItem
    from vibey.domain.engine.services.interfaces.design_spec_interface import DesignSpecInterface


@runtime_checkable
class ScriptedWorkPlanProducerInterface(Protocol):
    async def decompose(
        self, spec: DesignSpecInterface, *, checkout: CheckoutViewInterface | None = ...
    ) -> tuple[WorkItem, ...]: ...
