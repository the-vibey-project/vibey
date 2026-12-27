# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceRedaction` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
        SurfaceRequestRedactorInterface,
    )


@runtime_checkable
class SurfaceRedactionInterface(Protocol):
    @classmethod
    def surface_redactor(cls) -> SurfaceRequestRedactorInterface: ...
