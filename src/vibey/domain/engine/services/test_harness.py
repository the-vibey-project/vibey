# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING

from vibey.domain.engine.services.interfaces.test_harness_interface import TestHarnessInterface
from vibey.domain.engine.services.test_outcome_policy import TestOutcomePolicy
from vibey.domain.engine.services.value_digest import ValueDigest

if TYPE_CHECKING:
    from vibey.domain.engine.services.test_run_key import TestRunKey


class TestHarness(TestHarnessInterface):
    """What a test run is, how it is keyed, and how its outcome is classified (sub-doctrine 8.e,
    ADR-0045 sections 5 and 6).

    The test harness runs one test run at a time per machine, fed by a queue, and "a run is identified
    by what it tests -- the tree, the selection of tests and the environment -- so the same run asked
    for twice is answered once". `TestRunKey` is that identity. `TestOutcomePolicy` turns a pytest exit
    code into an outcome, by pytest's documented exit codes 0-5.

    Pure: no clock, no I/O, no async. The tree digest, the environment probe and the files are the
    infrastructure's job. Every later harness lane imports these types.

    These classes' names begin with `Test` because they are the harness's vocabulary; pytest does not
    collect them as tests as long as a test module imports this module whole, as the tests here do.
    """

    _GATE_TEXT = re.compile(r"[0-9]+")

    _ENV_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\*?")

    _NUL = "\x00"

    @classmethod
    @functools.cache
    def value_digest(cls) -> ValueDigest:
        return ValueDigest()

    @classmethod
    @functools.cache
    def test_run_key(cls) -> TestRunKey:
        from vibey.domain.engine.services.test_run_key import TestRunKey

        return TestRunKey()

    @classmethod
    @functools.cache
    def test_outcome_policy(cls) -> TestOutcomePolicy:
        return TestOutcomePolicy()

    """Stateless, so one instance of each serves. Annotated with the interface so `mypy --strict`
checks the class against its seam."""
