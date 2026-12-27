# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the sovereign DECOMPOSE provider.

Mirrors `vibey/infrastructure/engines/gptossloop_decompose.py` (ADR-0016). The runtime
seam BuildDecomposeHandler consumes is `WorkPlanProducer` in
`application/interfaces/build.py`; this declares it again beside the class, together
with the grammar the class is judged by. Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.checkout_view_interface import (
        CheckoutViewInterface,
    )
    from vibey.domain.engine.models.work_item import WorkItem


@runtime_checkable
class GptossloopWorkPlanProducerInterface(Protocol):
    def schema(self, criteria_ids: Sequence[str]) -> dict[str, object]:
        """The JSON schema a decomposition of a spec with these criteria must match."""
        ...

    async def decompose(
        self, spec: Any, *, checkout: CheckoutViewInterface | None = ...
    ) -> tuple[WorkItem, ...]:
        """A whole, valid plan, or ValueError naming why not -- never part of one. Given
        a checkout, a plan whose verification names a file nothing provides is invalid."""
        ...
