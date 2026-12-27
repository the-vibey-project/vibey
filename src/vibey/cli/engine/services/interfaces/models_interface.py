# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Models` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.family_view import FamilyView
    from vibey.cli.engine.services.interfaces.models_command_interface import ModelsCommandInterface


@runtime_checkable
class ModelsInterface(Protocol):
    @staticmethod
    def vars_of(family: FamilyView) -> dict[str, str]: ...

    @classmethod
    def models(cls) -> ModelsCommandInterface: ...
