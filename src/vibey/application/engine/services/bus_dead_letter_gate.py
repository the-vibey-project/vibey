# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Final

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.interfaces.bus_dead_letter_gate_interface import (
    BusDeadLetterGateInterface,
)


class BusDeadLetterGate(BusDeadLetterGateInterface):
    """The gate a parked dead letter carries: what died, where, why, and the two answers.

    Every value shown comes from the message's own headers, which its publisher wrote, so
    each is quoted and cut to `SHOWN_CHARS`: data for a person to read, never text that can
    pass for the prompt's own (SD-01 §4).
    """

    SHOWN_CHARS: Final = 200

    def request(self, payload: Mapping[str, object], *, note: str = "") -> HumanGateRequest:
        from vibey.application.engine.services.bus_dead_letter_handler import BusDeadLetterHandler

        replayable = (
            isinstance(payload.get("payload"), Mapping)
            and not payload.get("truncated", False)
            and payload.get("origin_owned") is True
        )
        origin = self._shown(payload.get("origin_queue"))
        lead = f"{note} " if note else ""
        replay = (
            f"`--choice {BusDeadLetterHandler.REPLAY}` publishes it back to {origin} "
            "(at least once: its consumer must be idempotent); "
            if replayable
            else (
                "It cannot be replayed: its body is not a whole JSON object, or the queue its "
                "headers name is not one vibey owns. "
            )
        )
        return HumanGateRequest(
            kind=BusDeadLetterHandler.BUS_DEAD_LETTER_GATE_KIND,
            prompt=(
                f"{lead}A message dead-lettered from {origin} "
                f"(reason: {self._shown(payload.get('reason'))}) waits on "
                f"{self._shown(payload.get('queue'))} as {self._shown(payload.get('identity'))}. "
                f"Nothing retries it on its own. {replay}"
                f"`--choice {BusDeadLetterHandler.DISMISS}` settles it with nothing sent. The broker's copy stays "
                "on the dead-letter queue either way."
            ),
            options=(BusDeadLetterHandler.REPLAY, BusDeadLetterHandler.DISMISS)
            if replayable
            else (BusDeadLetterHandler.DISMISS,),
        )

    def _shown(self, value: object) -> str:
        return repr(str(value)[: self.SHOWN_CHARS])
