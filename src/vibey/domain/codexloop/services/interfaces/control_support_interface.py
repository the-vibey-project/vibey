# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ControlSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.stop_outranks_result import StopOutranksResult


@runtime_checkable
class ControlSupportInterface(Protocol):
    @staticmethod
    def parse_control(data: Mapping[str, object]) -> Any: ...

    @staticmethod
    def stop_outranks(commands: Sequence[Any]) -> StopOutranksResult:
        """Stop always wins, but a pending wind-down is held, not dropped."""
        ...
