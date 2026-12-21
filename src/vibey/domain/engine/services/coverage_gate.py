# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Self

from vibey.domain.engine.services.interfaces.coverage_gate_interface import CoverageGateInterface


@dataclass(frozen=True, slots=True)
class CoverageGate(CoverageGateInterface):
    """A coverage floor: files matching `include` must reach `fail_under` percent."""

    include: str
    fail_under: int

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.test_harness import TestHarness

        if not self.include or TestHarness._NUL in self.include or "=" in self.include:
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
        from vibey.domain.engine.services.test_harness import TestHarness

        include, separator, minimum = text.rpartition("=")
        if not separator or not include or TestHarness._GATE_TEXT.fullmatch(minimum) is None:
            raise ValueError(f"a gate is INCLUDE=MIN, got {text!r}")
        return cls(include, int(minimum))
