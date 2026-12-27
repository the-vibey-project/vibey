# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@dataclass(frozen=True, slots=True)
class GateAnswerOutcome:
    """What answering a gate did: the gate as it now stands, and whether this request
    had already answered it (`replayed`), in which case nothing was written."""

    record: HumanGateRecord
    replayed: bool = False
