# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the surface wire codec.

Mirrors `vibey/domain/surface_protocol.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest
    from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
    from vibey.domain.engine.models.surface_reply import SurfaceReply


@runtime_checkable
class SurfaceProtocolCodecInterface(Protocol):
    """Writes and reads the surface request, reply and dead letter, strictly."""

    def encode_request(self, request: SurfaceRequest) -> dict[str, object]: ...

    def encode_reply(self, reply: SurfaceReply) -> dict[str, object]: ...

    def encode_dead(self, dead: SurfaceDeadLetter) -> dict[str, object]: ...

    def decode_request(self, raw: Mapping[str, object]) -> SurfaceRequest:
        """Raises `MalformedSurfaceMessage` on anything but a well-formed request."""
        ...

    def decode_reply(self, raw: Mapping[str, object]) -> SurfaceReply:
        """Raises `MalformedSurfaceMessage` on anything but a well-formed reply."""
        ...

    def decode_dead(self, raw: Mapping[str, object]) -> SurfaceDeadLetter:
        """Raises `MalformedSurfaceMessage` on anything but a well-formed dead letter."""
        ...

    def request_to_bytes(self, request: SurfaceRequest) -> bytes: ...

    def reply_to_bytes(self, reply: SurfaceReply) -> bytes: ...

    def dead_to_bytes(self, dead: SurfaceDeadLetter) -> bytes: ...

    def request_from_bytes(self, body: bytes) -> SurfaceRequest: ...

    def reply_from_bytes(self, body: bytes) -> SurfaceReply: ...

    def dead_from_bytes(self, body: bytes) -> SurfaceDeadLetter: ...

    def clip(self, detail: str) -> str:
        """`detail` cut to the most a message may carry."""
        ...
