# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_readiness_interface import (
    LoopReadinessInterface,
)


class LoopReadiness(LoopReadinessInterface):
    """Counts consumers: the router on the intake queue, and a seat on any seat queue.

    Any seat, not the model's own: a `--role all` service holds one seat at a time and
    switches to the pinned one when the run reaches it (ADR-0046 §4)."""

    def __init__(self, *, amqp: AmqpClientInterface, names: RunQueueNamesInterface) -> None:
        self._amqp = amqp
        self._names = names

    async def unready_reason(
        self, loop_id: Loop, seats: Mapping[str, str], model: str
    ) -> str | None:
        if model not in seats.values():
            declared = ", ".join(seats.values())
            return f"{model} is not a declared {loop_id.value} seat (declared: {declared})"
        if not await self._amqp.consumer_count(self._names.intake_queue(loop_id)):
            return f"no {loop_id.value} router is consuming (start `vibey loop-service`)"
        for seat in seats:
            if await self._amqp.consumer_count(self._names.seat_queue(loop_id, seat)):
                return None
        return f"no {loop_id.value} seat is consuming (start `vibey loop-service`)"
