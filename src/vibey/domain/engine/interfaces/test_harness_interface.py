# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the test harness's pure vocabulary.

Mirrors `vibey/domain/test_harness.py` (ADR-0016). Interfaces declare; they never consume. Each
names the others it needs; concrete types are imported only under TYPE_CHECKING, never at run
time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.test_harness import TestEnvironment, TestOutcome, TestSelection


@runtime_checkable
class CoverageGateInterface(Protocol):
    """A coverage floor for the files an include pattern names."""

    @property
    def include(self) -> str: ...

    @property
    def fail_under(self) -> int: ...


@runtime_checkable
class TestSelectionInterface(Protocol):
    """Which tests a run runs."""

    @property
    def command(self) -> tuple[str, ...]: ...

    @property
    def argv(self) -> tuple[str, ...]: ...

    @property
    def gates(self) -> tuple[CoverageGateInterface, ...]: ...

    @property
    def reusable(self) -> bool:
        """Whether a recorded answer may stand for this selection again."""
        ...

    @property
    def collects_coverage(self) -> bool: ...


@runtime_checkable
class TestEnvironmentInterface(Protocol):
    """What a run ran in."""

    @property
    def python(self) -> str: ...

    @property
    def distributions(self) -> str: ...

    @property
    def database(self) -> str: ...

    @property
    def env(self) -> tuple[tuple[str, str], ...]:
        """`(name, digest)` pairs, strictly increasing by name."""
        ...


@runtime_checkable
class EnvNamePatternsInterface(Protocol):
    """Which environment variable names a run's environment is made of."""

    @property
    def patterns(self) -> tuple[str, ...]: ...

    def matches(self, name: str) -> bool: ...

    def select(self, environ: Mapping[str, str]) -> tuple[tuple[str, str], ...]: ...


@runtime_checkable
class ValueDigestInterface(Protocol):
    """The digest an environment value is recorded as."""

    def of(self, value: str) -> str: ...


@runtime_checkable
class TestRunKeyInterface(Protocol):
    """What identifies a test run."""

    def canonical(
        self, tree: str, selection: TestSelection, environment: TestEnvironment
    ) -> str: ...

    def derive(self, tree: str, selection: TestSelection, environment: TestEnvironment) -> str: ...


@runtime_checkable
class TestOutcomePolicyInterface(Protocol):
    """Turns a pytest exit code into an outcome."""

    def classify(
        self, exit_code: int | None, *, timed_out: bool, gate_failures: int
    ) -> TestOutcome: ...
