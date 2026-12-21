# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the test harness's pure vocabulary.

Mirrors `vibey/domain/test_harness.py` (ADR-0016). Interfaces declare; they never consume. Each
names the others it needs; concrete types are imported only under TYPE_CHECKING, never at run
time.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CoverageGateInterface(Protocol):
    """A coverage floor for the files an include pattern names."""

    include: str

    fail_under: int
