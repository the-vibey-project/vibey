# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class LoopInstanceRefused(VibeyError):
    """The broker refused this loop's exclusive consumer: another instance already
    consumes the queue (sub-doctrine 8.c)."""

    def __init__(self, queue: str) -> None:
        self.queue = queue
        super().__init__(
            f"another instance already consumes {queue}: "
            "sub-doctrine 8.c runs a single instance per model"
        )
