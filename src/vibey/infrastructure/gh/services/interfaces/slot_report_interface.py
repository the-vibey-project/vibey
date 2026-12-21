# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlotReport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotReportInterface(Protocol):
    @staticmethod
    def bounds_cell(verdict: Mapping[str, Any] | None) -> str: ...

    @staticmethod
    def row(step: Mapping[str, Any], verdict: Mapping[str, Any] | None) -> str: ...

    @staticmethod
    def markdown(evidence: Mapping[str, Any]) -> str: ...
