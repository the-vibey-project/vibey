# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Feasibility` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


@runtime_checkable
class FeasibilityInterface(Protocol):
    @classmethod
    def default_stages(cls) -> tuple[StageInterface, ...]: ...

    @classmethod
    def stage_names(cls) -> tuple[str, ...]: ...
