# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.selection_interface import SelectionInterface


@dataclass(frozen=True)
class Selection(SelectionInterface):
    """The tests a change can affect. `full` is the answer to any doubt, with `reasons`.

    `tests` are the test files the map ties to the change, `always` the ones every selection
    carries (`tests/meta`, the architecture guards). A full selection names neither: it is the
    whole suite.
    """

    full: bool
    reasons: tuple[str, ...]
    tests: tuple[str, ...] = ()
    always: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    map_commit: str = ""
    base: str = ""

    @property
    def targets(self) -> tuple[str, ...]:
        return tuple(sorted({*self.tests, *self.always}))

    def as_json(self) -> dict[str, object]:
        return {
            "full": self.full,
            "reasons": list(self.reasons),
            "tests": list(self.tests),
            "always": list(self.always),
            "targets": list(self.targets),
            "changed": list(self.changed),
            "map_commit": self.map_commit,
            "base": self.base,
        }
