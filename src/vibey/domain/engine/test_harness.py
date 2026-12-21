# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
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

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar, Final, Self

from vibey.domain.engine.interfaces.test_harness_interface import (
    TestOutcomePolicyInterface,
    TestRunKeyInterface,
    ValueDigestInterface,
)

_GATE_TEXT = re.compile(r"[0-9]+")
_ENV_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\*?")
_NUL = "\x00"


@dataclass(frozen=True, slots=True)
class CoverageGate:
    """A coverage floor: files matching `include` must reach `fail_under` percent."""

    include: str
    fail_under: int

    def __post_init__(self) -> None:
        if not self.include or _NUL in self.include or "=" in self.include:
            raise ValueError(
                f"include must be non-empty and contain neither NUL nor '=', got {self.include!r}"
            )
        if isinstance(self.fail_under, bool) or not 0 <= self.fail_under <= 100:
            raise ValueError(
                f"fail_under must be an integer from 0 to 100, got {self.fail_under!r}"
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        """`INCLUDE=MIN`, split on the last `=`."""
        include, separator, minimum = text.rpartition("=")
        if not separator or not include or _GATE_TEXT.fullmatch(minimum) is None:
            raise ValueError(f"a gate is INCLUDE=MIN, got {text!r}")
        return cls(include, int(minimum))


@dataclass(frozen=True, slots=True)
class TestSelection:
    """Which tests a run runs: the command, its arguments and its coverage gates."""

    __test__: ClassVar[bool] = False
    CACHE_DEPENDENT_FLAGS: ClassVar[frozenset[str]] = frozenset(
        {
            "--lf",
            "--last-failed",
            "--ff",
            "--failed-first",
            "--nf",
            "--new-first",
            "--sw",
            "--stepwise",
            "--sw-skip",
            "--stepwise-skip",
        }
    )
    """Flags whose result depends on pytest's cache, not on the tree: such a run is never reused."""

    command: tuple[str, ...]
    argv: tuple[str, ...]
    gates: tuple[CoverageGate, ...] = ()

    def __post_init__(self) -> None:
        if not self.command:
            raise ValueError("command must not be empty")
        if any(_NUL in item for item in self.command):
            raise ValueError("command must not contain NUL")
        if any(_NUL in item for item in self.argv):
            raise ValueError("argv must not contain NUL")

    @property
    def reusable(self) -> bool:
        """Whether a recorded answer may stand for this selection again."""
        return not any(item in self.CACHE_DEPENDENT_FLAGS for item in self.argv)

    @property
    def collects_coverage(self) -> bool:
        return any(item == "--cov" or item.startswith("--cov=") for item in self.argv)


@dataclass(frozen=True, slots=True)
class EnvNamePatterns:
    """Which environment variable names a run's environment is made of: exact names, or a
    prefix ending in `*`."""

    patterns: tuple[str, ...]

    def __post_init__(self) -> None:
        for pattern in self.patterns:
            if _ENV_PATTERN.fullmatch(pattern) is None:
                raise ValueError(f"patterns must match [A-Za-z_][A-Za-z0-9_]*\\*?, got {pattern!r}")

    def matches(self, name: str) -> bool:
        return any(
            name.startswith(pattern[:-1]) if pattern.endswith("*") else name == pattern
            for pattern in self.patterns
        )

    def select(self, environ: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
        return tuple(sorted((name, value) for name, value in environ.items() if self.matches(name)))


class ValueDigest:
    """The digest an environment value is recorded as, so the key never holds a secret."""

    @staticmethod
    def of(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class TestEnvironment:
    """What a run ran in: the interpreter, the installed distributions, the database and the
    chosen environment variables, as `(name, digest)` pairs sorted by name."""

    __test__: ClassVar[bool] = False

    python: str
    distributions: str
    database: str
    env: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        names = [name for name, _ in self.env]
        if any(later <= earlier for earlier, later in zip(names, names[1:], strict=False)):
            raise ValueError("env names must be strictly increasing: sorted and unique")

    @classmethod
    def from_values(
        cls,
        *,
        python: str,
        distributions: str,
        database: str,
        values: Sequence[tuple[str, str]],
    ) -> Self:
        env = tuple(sorted((name, ValueDigest.of(value)) for name, value in values))
        return cls(python=python, distributions=distributions, database=database, env=env)


class TestRunKey:
    """What identifies a test run: the tree, the selection and the environment."""

    __test__: ClassVar[bool] = False
    SCHEMA: ClassVar[str] = "vibey.test.key/1"

    @staticmethod
    def canonical(tree: str, selection: TestSelection, environment: TestEnvironment) -> str:
        body = {
            "schema": TestRunKey.SCHEMA,
            "tree": tree,
            "selection": {
                "command": list(selection.command),
                "argv": list(selection.argv),
                "gates": [[gate.include, gate.fail_under] for gate in selection.gates],
            },
            "environment": {
                "python": environment.python,
                "distributions": environment.distributions,
                "database": environment.database,
                "env": dict(environment.env),
            },
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    @staticmethod
    def derive(tree: str, selection: TestSelection, environment: TestEnvironment) -> str:
        canonical = TestRunKey.canonical(tree, selection, environment)
        return hashlib.sha256(canonical.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class MachineLoad:
    """The machine's load averages and core count when a run was asked for or started."""

    load1: float
    load5: float
    load15: float
    cpu_count: int | None

    def __post_init__(self) -> None:
        for name in ("load1", "load5", "load15"):
            if not getattr(self, name) >= 0:  # also refuses NaN
                raise ValueError(f"{name} must be at least 0, got {getattr(self, name)!r}")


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


class TestOutcomePolicy:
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


class TestRouteMode(StrEnum):
    """How a test command is routed (`VIBEY_HARNESS_ROUTE`)."""

    __test__ = False

    OFF = "off"
    LOCKED = "locked"
    QUEUE = "queue"

    @classmethod
    def parse(cls, text: str) -> Self:
        try:
            return cls(text.strip().lower())
        except ValueError:
            raise ValueError(
                f"vibey_harness_route must be one of off, locked, queue; got {text!r}"
            ) from None


VALUE_DIGEST: Final[ValueDigestInterface] = ValueDigest()
TEST_RUN_KEY: Final[TestRunKeyInterface] = TestRunKey()
TEST_OUTCOME_POLICY: Final[TestOutcomePolicyInterface] = TestOutcomePolicy()
"""Stateless, so one instance of each serves. Annotated with the interface so `mypy --strict`
checks the class against its seam."""
