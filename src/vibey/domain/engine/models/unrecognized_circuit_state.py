# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedCircuitState(UnrecognizedValue):
    """A stored circuit state this vibey has no `CircuitState` member for
    (vibey#287). `circuit_state` is a Postgres enum a newer vibey widens with a
    migration. An older selector cannot tell whether such a circuit admits a run,
    so it does not select the engine; it never crashes on the row."""

    members: ClassVar[frozenset[str]] = frozenset(state.value for state in CircuitState)
