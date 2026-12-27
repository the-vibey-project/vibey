# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.infrastructure.gh.models.impact_interface import ImpactInterface
from vibey.infrastructure.gh.services.interfaces.impact_map_interface import ImpactMapInterface


@dataclass(frozen=True)
class ImpactMap(ImpactMapInterface):
    """Which test files execute which source file, and the commit the answer is about.

    `sources` is what the instrumented run saw (coverage dynamic contexts); `imports` is what
    the test files import by name, which closes the one gap contexts have: a line that only
    runs while a module is imported belongs to no test. A file is KNOWN when either names it.
    """

    commit: str
    dirty: bool
    built_at: str
    sources: Mapping[str, tuple[str, ...]]
    imports: Mapping[str, tuple[str, ...]]
    pytest_returncode: int = 0
    schema: int = ImpactInterface.MAP_SCHEMA

    def known(self, path: str) -> bool:
        return path in self.sources or path in self.imports

    def tests_for(self, path: str) -> tuple[str, ...]:
        return tuple(sorted({*self.sources.get(path, ()), *self.imports.get(path, ())}))
