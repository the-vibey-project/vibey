# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReachVerdict(StrEnum):
    FAIL = "fail"
    PASS = "pass"  # nosec B105 - a verdict name, not a password
    UNKNOWN = "unknown"

    @property
    def mark(self) -> str:
        """How `vibey doctor` prints it."""
        return self.value.upper()
