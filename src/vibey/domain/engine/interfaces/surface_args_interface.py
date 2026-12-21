# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the surface operations' argument and result codec.

Mirrors `vibey/domain/surface_args.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.surface_catalogue import OperationSpec


@runtime_checkable
class SurfaceArgsCodecInterface(Protocol):
    """Types an operation's arguments and result for the wire, bytes as base64."""

    def to_wire(self, spec: OperationSpec, args: Mapping[str, object]) -> dict[str, object]:
        """The caller's side. A mistake is a `ValueError`, raised before anything is published."""
        ...

    def from_wire(self, spec: OperationSpec, wire: Mapping[str, object]) -> dict[str, object]:
        """The lane's side. Raises `MalformedSurfaceMessage` on anything `to_wire` would refuse."""
        ...

    def result_to_wire(self, spec: OperationSpec, value: object) -> object:
        """The lane's side. A `ValueError` means an adapter broke its port."""
        ...

    def result_from_wire(self, spec: OperationSpec, wire: object) -> object:
        """The caller's side. Raises `MalformedSurfaceMessage` on a mismatch."""
        ...
