# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.dead_letter import DeadLetter


@dataclass(frozen=True, slots=True)
class DeadLetterPeek:
    """A bounded read of one dead-letter queue, and whether it read the whole span."""

    queue: str
    depth: int
    items: tuple[DeadLetter, ...] = ()

    @property
    def complete(self) -> bool:
        """Whether every message on the queue was read. A partial read is reported as
        partial, never as the whole (10.g)."""
        return len(self.items) >= self.depth
