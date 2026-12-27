# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import ClassVar

from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.services.interfaces.test_outcome_policy_interface import (
    TestOutcomePolicyInterface,
)


class TestOutcomePolicy(TestOutcomePolicyInterface):
    """Turns a pytest exit code into an outcome."""

    __test__: ClassVar[bool] = False

    def classify(
        self, exit_code: int | None, *, timed_out: bool, gate_failures: int
    ) -> TestOutcome:
        if timed_out:
            return TestOutcome.TIMED_OUT
        # No code, a signal (negative) and pytest's internal error (3) are all a crash.
        if exit_code is None or exit_code < 0 or exit_code == 3:
            return TestOutcome.CRASHED
        if exit_code == 0 and gate_failures == 0:
            return TestOutcome.PASSED
        return TestOutcome.FAILED
