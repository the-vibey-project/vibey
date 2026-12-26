# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime


class EngineQueueSaturated(Exception):
    """A loop's queue did not take a run in time (ADR-0046 §5): busy, not out of capacity.

    The worker defers the job with ``capacity=False``: no circuit opens, no attempt is spent,
    and it never becomes a paid fallback -- busy is not "cannot carry" (sub-doctrine 8.a).
    """

    def __init__(self, retry_at: datetime, detail: str) -> None:
        super().__init__(detail)
        self.retry_at = retry_at
        self.detail = detail
