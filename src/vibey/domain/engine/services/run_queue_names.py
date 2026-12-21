# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.residency import Residency
from vibey.domain.engine.services.interfaces.run_queue_names_interface import RunQueueNamesInterface


class RunQueueNames(RunQueueNamesInterface):
    """The exchanges, queues and routing keys of ADR-0046 §3, under one `[bus] prefix`."""

    def __init__(self, prefix: str = "vibey") -> None:
        self._prefix = prefix

    @property
    def prefix(self) -> str:
        return self._prefix

    def runs_exchange(self) -> str:
        return f"{self._prefix}.runs"

    def dead_exchange(self) -> str:
        return f"{self._prefix}.runs.dlx"

    def control_exchange(self) -> str:
        return f"{self._prefix}.runs.control"

    def intake_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}"

    def intake_key(self, loop: Loop) -> str:
        return str(loop)

    def seat_queue(self, loop: Loop, seat: str) -> str:
        return f"{self._prefix}.runs.{loop}.{self._seat(seat)}"

    def seat_key(self, loop: Loop, seat: str) -> str:
        return f"{loop}.{self._seat(seat)}"

    def probe_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}.probe"

    def probe_key(self, loop: Loop) -> str:
        return f"{loop}.probe"

    def intake_dead_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}.dead"

    def seat_dead_queue(self, loop: Loop, seat: str) -> str:
        return f"{self._prefix}.runs.{loop}.{self._seat(seat)}.dead"

    def control_keys(self, loop: Loop) -> tuple[str, str]:
        return (str(loop), "all")

    def queue_arguments(
        self, *, dead_key: str, delivery_limit: int, consumer_timeout_seconds: int
    ) -> dict[str, object]:
        return {
            "x-queue-type": "quorum",
            "x-delivery-limit": delivery_limit,
            "x-dead-letter-exchange": self.dead_exchange(),
            "x-dead-letter-routing-key": dead_key,
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
            "x-consumer-timeout": consumer_timeout_seconds * 1000,
        }

    @staticmethod
    def _seat(seat: str) -> str:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        if not RunProtocol._SEAT.fullmatch(seat):
            raise ValueError(
                f"seat {seat!r} is not a seat name: lower-case letters, digits and '-', "
                "with at most one '.'"
            )
        if seat in Residency.RESERVED_SEATS:
            raise ValueError(f"seat {seat!r} is reserved")
        return seat
