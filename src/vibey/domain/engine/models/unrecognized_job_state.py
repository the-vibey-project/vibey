# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedJobState(UnrecognizedValue):
    """A stored job state this vibey has no `JobState` member for (vibey#287).

    `job_state` is a Postgres enum a newer vibey widens with a migration. The claim
    only ever takes a `ready` row, so an older worker never works such a job; it
    still reads and counts it, under its stored name, when it reports the queue.
    """

    members: ClassVar[frozenset[str]] = frozenset(state.value for state in JobState)
