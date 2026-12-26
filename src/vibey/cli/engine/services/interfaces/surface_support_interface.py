# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.surface_dead_letters_command_interface import (
        SurfaceDeadLettersCommandInterface,
    )


@runtime_checkable
class SurfaceSupportInterface(Protocol):
    @classmethod
    def dead_letters_instance(cls) -> SurfaceDeadLettersCommandInterface: ...

    @staticmethod
    def surface(ctx: Any) -> None:
        """Look after the sovereign surfaces' lanes."""
        ...

    @staticmethod
    def surface_dead_letters(
        surface: str | None = ...,
        include_answered: bool = ...,
        limit: int = ...,
        as_json: bool = ...,
    ) -> None:
        """List the operations a surface lane gave up on, newest first."""
        ...
