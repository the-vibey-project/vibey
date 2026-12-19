# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams of scripts/prepush_tier.py: declared here, consumed there (ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class TierResult:
    """What one command did: its exit status and, when it was captured, what it printed."""

    returncode: int
    output: str = ""


class TierRunnerInterface(Protocol):
    """Runs one command from the repository root; the seam that lets the tier be tested."""

    def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult: ...


class PrePushTierInterface(Protocol):
    """The pre-push tier (T1): which steps a push runs, and the run over them."""

    def base(self) -> tuple[str | None, str]:
        """The revision the push is measured against, or `None` and the reason there is none."""
        ...

    def select(self, base: str) -> Mapping[str, object] | None:
        """`vibey-gh test-impact select --json` for `base`, or `None` when it cannot be read."""
        ...

    def steps(
        self, base: str | None, selection: Mapping[str, object] | None
    ) -> list[tuple[str, list[str]]]:
        """The named commands, in order, this push runs."""
        ...

    def run(self) -> int:
        """Run the tier; 0 only when every step passed. A push never passes having run nothing."""
        ...
