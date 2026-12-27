# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.recorded_input import RecordedInput
from vibey.domain.engine.services.run_input import RunInput


@dataclass(frozen=True, slots=True)
class Reconciled:
    given: tuple[RunInput, ...]
    unrecorded: int
    missing: tuple[RecordedInput, ...]
