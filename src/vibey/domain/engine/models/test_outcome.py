# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class TestOutcome(StrEnum):
    """How a test run ended."""

    __test__ = False

    PASSED = "passed"
    FAILED = "failed"
    CRASHED = "crashed"
    TIMED_OUT = "timed_out"
    UNEXECUTABLE = "unexecutable"
    ABANDONED = "abandoned"

    def is_reusable(self) -> bool:
        """A passed or failed run is an answer; nothing else is."""
        return self in (TestOutcome.PASSED, TestOutcome.FAILED)

    def is_dead_letter(self) -> bool:
        """A run that could not give an answer, set aside for a person."""
        return self in (TestOutcome.CRASHED, TestOutcome.TIMED_OUT, TestOutcome.UNEXECUTABLE)
