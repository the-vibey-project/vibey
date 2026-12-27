# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dead letter, parked for a person, and what happens when they answer (ADR-0056).

The reaper never deletes a dead letter. It parks one as a `bus.dead_letter` job and raises
a `bus_dead_lettered` gate beside it, in one transaction, with the message's body, the
queue it died on and the broker's reason in the job's payload. No worker waits on the
answer: the job holds no lease while it is parked.

The answer re-readies the job, and this handler settles it:

- ``--choice replay`` publishes the body back to the queue it was dead-lettered from --
  only a queue vibey owns, since that name comes from the message's own headers.
  Delivery is at least once -- a worker that dies after the publish and before the ack
  publishes it again on the retry -- so the consumer must be idempotent, as every vibey
  consumer is. A body the broker cut short, or one that is not a JSON object, is never
  replayed: the gate is raised again, saying so.
- ``--choice dismiss`` settles it with nothing sent.

Either way the broker's copy stays on the dead-letter queue as evidence; clearing it is a
person's act, never a reaper's. Any other answer raises the gate again.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.bus_dead_letter_gate_interface import (
    BusDeadLetterGateInterface,
)
from vibey.application.engine.services.interfaces.bus_dead_letter_handler_interface import (
    BusDeadLetterHandlerInterface,
)
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.domain.engine.services.interfaces.broker_policy_interface import BrokerPolicyInterface

if TYPE_CHECKING:
    from vibey.application.engine.services.bus_dead_letter_gate import BusDeadLetterGate


class BusDeadLetterHandler(BusDeadLetterHandlerInterface):
    """Settles a parked `bus.dead_letter` job by its gate's answer."""

    BUS_DEAD_LETTER_KIND: Final = "bus.dead_letter"

    BUS_DEAD_LETTER_GATE_KIND: Final = "bus_dead_lettered"

    REPLAY: Final = "replay"

    DISMISS: Final = "dismiss"

    @classmethod
    @functools.cache
    def bus_dead_letter_gate(cls) -> BusDeadLetterGate:
        from vibey.application.engine.services.bus_dead_letter_gate import BusDeadLetterGate

        return BusDeadLetterGate()

    def __init__(
        self,
        *,
        gates: HumanGateRepositoryInterface,
        bus: BusPortInterface,
        owner: BrokerPolicyInterface,
        gate: BusDeadLetterGateInterface | None = None,
    ) -> None:
        if gate is None:
            gate = BusDeadLetterHandler.bus_dead_letter_gate()
        self._gates = gates
        self._bus = bus
        self._owner = owner
        self._gate = gate

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        choice = self._choice(await self._gates.latest_for_job(job.id))
        identity = str(job.payload.get("identity"))
        if choice == BusDeadLetterHandler.DISMISS:
            return Success({"dismissed": identity})
        if choice == BusDeadLetterHandler.REPLAY:
            body = job.payload.get("payload")
            origin = job.payload.get("origin_queue")
            # The origin comes from the message's own headers, which its publisher wrote:
            # replay only into a queue vibey owns, or a forged `x-first-death-queue` would
            # have vibey publish into someone else's queue (#1108 review finding 11).
            if (
                isinstance(body, Mapping)
                and isinstance(origin, str)
                and origin
                and self._owner.owns(origin)
                and not job.payload.get("truncated", False)
            ):
                await self._bus.publish(origin, dict(body))
                return Success({"replayed": identity, "to": origin})
            return Park(
                self._gate.request(job.payload, note="That dead letter cannot be replayed.")
            )
        return Park(
            self._gate.request(
                job.payload,
                note=f"Answer --choice {BusDeadLetterHandler.REPLAY} or --choice {BusDeadLetterHandler.DISMISS}.",
            )
        )

    @staticmethod
    def _choice(gate: HumanGateRecord | None) -> str | None:
        if gate is None or gate.answer is None:
            return None
        value = gate.answer.get("choice")
        return value.strip().lower() if isinstance(value, str) else None
