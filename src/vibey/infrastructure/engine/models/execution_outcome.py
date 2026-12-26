# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""How one bounded execution of a test run ended (issue #453)."""

from dataclasses import dataclass

from vibey.domain.engine.models.machine_load import MachineLoad


@dataclass(frozen=True, slots=True)
class ExecutionOutcome:
    exit_code: int | None
    timed_out: bool
    unexecutable: bool
    detail: str
    duration_seconds: float
    output_tail: str
    load_before: MachineLoad | None
    load_after: MachineLoad | None
