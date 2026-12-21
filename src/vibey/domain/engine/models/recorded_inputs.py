# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.recorded_input import RecordedInput


@dataclass(frozen=True, slots=True)
class RecordedInputs:
    """The live adds, in ledger order: every add a failure correction has not cancelled."""

    added: tuple[RecordedInput, ...]
