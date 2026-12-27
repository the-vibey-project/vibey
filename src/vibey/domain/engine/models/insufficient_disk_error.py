# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The refusal of a write that does not fit on its filesystem (issue #1609)."""

from vibey.domain.engine.models.disk_fit import DiskFit
from vibey.domain.engine.models.vibey_error import VibeyError


class InsufficientDiskError(VibeyError):
    def __init__(self, message: str, fit: DiskFit) -> None:
        super().__init__(message)
        self.fit = fit
