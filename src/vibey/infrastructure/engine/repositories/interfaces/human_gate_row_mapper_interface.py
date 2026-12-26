# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HumanGateRowMapper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class HumanGateRowMapperInterface(Protocol):
    def read(self, row: Mapping[str, Any]) -> HumanGateRecord:
        """The row's record, its JSON columns decoded."""
        ...
