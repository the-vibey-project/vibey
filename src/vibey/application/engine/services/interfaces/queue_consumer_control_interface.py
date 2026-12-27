# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a worker may tell its queue consumer: how much to hold, and to let go."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class QueueConsumerControlInterface(Protocol):
    def set_prefetch(self, n: int) -> None:
        """How many jobs this process may hold at once; before the first claim."""
        ...

    async def drain(self) -> int:
        """Stop consuming; returns how many undelivered messages went back."""
        ...
