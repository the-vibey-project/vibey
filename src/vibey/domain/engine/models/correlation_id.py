# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CorrelationId:
    """One delivery's correlation id. Frozen, because a delivery that
    acquires a second id has stopped being traceable."""

    value: UUID

    def __str__(self) -> str:
        return str(self.value)
