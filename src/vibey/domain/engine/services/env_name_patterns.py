# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.env_name_patterns_interface import (
    EnvNamePatternsInterface,
)
from vibey.domain.engine.services.test_harness import TestHarness


@dataclass(frozen=True, slots=True)
class EnvNamePatterns(EnvNamePatternsInterface):
    """Which environment variable names a run's environment is made of: exact names, or a
    prefix ending in `*`."""

    patterns: tuple[str, ...]

    def __post_init__(self) -> None:
        for pattern in self.patterns:
            if TestHarness._ENV_PATTERN.fullmatch(pattern) is None:
                raise ValueError(f"patterns must match [A-Za-z_][A-Za-z0-9_]*\\*?, got {pattern!r}")

    def matches(self, name: str) -> bool:
        return any(
            name.startswith(pattern[:-1]) if pattern.endswith("*") else name == pattern
            for pattern in self.patterns
        )

    def select(self, environ: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
        return tuple(sorted((name, value) for name, value in environ.items() if self.matches(name)))
