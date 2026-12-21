# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.checkout_view_interface import (
        CheckoutViewInterface,
    )
    from vibey.domain.engine.models.work_item import WorkItem


@runtime_checkable
class WorkPlanProducerInterface(Protocol):
    async def decompose(
        self, spec: Any, *, checkout: CheckoutViewInterface | None = ...
    ) -> tuple[WorkItem, ...]:
        """A whole plan. Given a `checkout`, a producer that can re-ask its model should
        refuse a plan whose verification names files nothing provides; the handler
        judges the returned plan against the same checkout either way."""
        ...
