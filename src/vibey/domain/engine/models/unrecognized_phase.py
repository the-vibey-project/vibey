# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedPhase(UnrecognizedValue):
    """A stored phase this vibey has no `Phase` member for (vibey#287).

    `phase` is a Postgres enum, so a newer vibey widens it with a migration -- and a
    rolling upgrade runs that migration while older workers are still in the fleet.
    An event, a job or a project row can then carry a phase an older worker has
    never heard of. It keeps the row; it never acts on the phase: no transition out
    of it is legal here, no job in it is claimed, and a project in it is declined.
    """

    members: ClassVar[frozenset[str]] = frozenset(phase.value for phase in Phase)
