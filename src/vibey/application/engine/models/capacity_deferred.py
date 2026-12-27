# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime


class CapacityDeferred(Exception):
    def __init__(
        self,
        retry_at: datetime,
        detail: str,
        *,
        capacity_state: str | None = None,
    ) -> None:
        super().__init__(detail)
        self.retry_at = retry_at
        self.detail = detail
        self.capacity_state = capacity_state
