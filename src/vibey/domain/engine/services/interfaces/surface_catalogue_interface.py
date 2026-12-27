# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind looking up a surface operation.

Mirrors `vibey/domain/surface_catalogue.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.operation_spec import OperationSpec
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceCatalogueInterface(Protocol):
    def get(self, surface: SurfaceName, operation: str) -> OperationSpec:
        """The operation's row, or the lane's own `_ping`. An unknown operation is a
        `KeyError` that names the surface."""
        ...

    def for_surface(self, surface: SurfaceName) -> tuple[OperationSpec, ...]:
        """The surface's rows in table order; `_ping` is not a row."""
        ...

    def surfaces(self) -> tuple[SurfaceName, ...]:
        """Every surface that has a lane."""
        ...

    def parse_surface(self, raw: str) -> SurfaceName:
        """A surface from a typed name. The bus and unknown names raise `ValueError`."""
        ...
