# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

    from vibey.cli.engine.services.interfaces.surface_dead_letters_command_interface import (
        SurfaceDeadLettersCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.surface_ping_command_interface import (
        SurfacePingCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.surface_requeue_command_interface import (
        SurfaceRequeueCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.surface_serve_command_interface import (
        SurfaceServeCommandInterface,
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

    @classmethod
    def serve_instance(cls) -> SurfaceServeCommandInterface: ...

    @classmethod
    def ping_instance(cls) -> SurfacePingCommandInterface: ...

    @staticmethod
    def surface_serve(name: str | None = ..., all_: bool = ...) -> None:
        """Run a surface's lane until it is stopped."""
        ...

    @staticmethod
    def surface_ping(name: str | None = ..., all_: bool = ..., as_json: bool = ...) -> None:
        """Ask a surface's lane who it is."""
        ...

    @classmethod
    def requeue_instance(cls) -> SurfaceRequeueCommandInterface: ...

    @staticmethod
    def surface_requeue(dead_letter_id: UUID, answered_by: str | None = ...) -> None:
        """Grant a parked operation: send it to its lane again."""
        ...
