# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RunRecordInterface(Protocol):
    """What one run of the review workflow recorded, and where the answer came from."""

    run_id: int

    created_at: str

    conclusion: str

    source: str

    record: Mapping[str, Any] | None

    problem: str
