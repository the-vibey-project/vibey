# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@dataclass(frozen=True, slots=True)
class Park:
    request: HumanGateRequest
    gate: HumanGateRecord | None = None
    #: Kept as the job's `last_error`, for a park that follows a failure.
    error: Mapping[str, object] | None = None
