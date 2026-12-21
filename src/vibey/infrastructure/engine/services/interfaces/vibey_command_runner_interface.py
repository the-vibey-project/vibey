# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams of `infrastructure/hub/lifecycle.py` (ADR-0016, ADR-0091). Interfaces declare; they
never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.hub_command_result import HubCommandResult


@runtime_checkable
class VibeyCommandRunnerInterface(Protocol):
    """Runs one `vibey` command line on this host and says what it printed and how it ended."""

    def run(self, args: Sequence[str]) -> HubCommandResult: ...
