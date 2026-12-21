# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Cost` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.cost_command_interface import CostCommandInterface
    from vibey.cli.engine.services.interfaces.cost_presenter_interface import CostPresenterInterface


@runtime_checkable
class CostInterface(Protocol):
    @classmethod
    def cost_presenter(cls) -> CostPresenterInterface: ...

    @classmethod
    def cost(cls) -> CostCommandInterface: ...
