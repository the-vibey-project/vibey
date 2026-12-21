# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceProtocol` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
        SurfaceProtocolCodecInterface,
    )


@runtime_checkable
class SurfaceProtocolInterface(Protocol):
    @classmethod
    def surface_protocol(cls) -> SurfaceProtocolCodecInterface: ...
