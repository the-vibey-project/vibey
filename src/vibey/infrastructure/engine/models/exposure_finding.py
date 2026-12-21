# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExposureFinding:
    """One doctor line: PASS, FAIL or UNKNOWN, and what it rests on."""

    mark: str
    detail: str

    @property
    def ok(self) -> bool:
        """False only for FAIL: UNKNOWN is reported, never passed off as a failure."""
        return self.mark != "FAIL"
