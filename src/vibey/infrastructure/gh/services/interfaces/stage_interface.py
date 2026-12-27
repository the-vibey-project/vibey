# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.requirement_interface import (
        RequirementInterface,
    )


@runtime_checkable
class StageInterface(Protocol):
    name: str

    requirements: tuple[RequirementInterface, ...]

    summary: str

    @classmethod
    def needing(cls, name: str, summary: str, *materials: str) -> StageInterface: ...
