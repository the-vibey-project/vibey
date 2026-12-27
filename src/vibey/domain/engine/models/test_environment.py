# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar, Self

from vibey.domain.engine.services.value_digest import ValueDigest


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
