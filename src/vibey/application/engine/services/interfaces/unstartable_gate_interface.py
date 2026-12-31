# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
    from vibey.application.engine.models.unstarted_command import UnstartedCommand


class UnstartableGateInterface(Protocol):
    def request(self, commands: Sequence[UnstartedCommand]) -> HumanGateRequest:
        """The gate asking the operator to make these commands startable."""
        ...

    def services_request(self, directory: str, detail: str) -> HumanGateRequest:
        """The gate asking the operator to fix services that would not come up."""
        ...
