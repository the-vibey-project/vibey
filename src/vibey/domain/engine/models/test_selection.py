# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.services.coverage_gate import CoverageGate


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
        from vibey.domain.engine.services.test_harness import TestHarness

        if not self.command:
            raise ValueError("command must not be empty")
        if any(TestHarness._NUL in item for item in self.command):
            raise ValueError("command must not contain NUL")
        if any(TestHarness._NUL in item for item in self.argv):
            raise ValueError("argv must not contain NUL")

    @property
    def reusable(self) -> bool:
        """Whether a recorded answer may stand for this selection again."""
        return not any(item in self.CACHE_DEPENDENT_FLAGS for item in self.argv)

    @property
    def collects_coverage(self) -> bool:
        return any(item == "--cov" or item.startswith("--cov=") for item in self.argv)
