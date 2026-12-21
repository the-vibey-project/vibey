# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Heat template renderer seam.

Mirrors `vibey/infrastructure/openstack/heat.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class HeatTemplateRendererInterface(Protocol):
    @property
    def image(self) -> str:
        """The container image the template's `image` parameter defaults to."""
        ...

    def render(self, spec: Any) -> dict[str, Any]:
        """A HOT template for the spec, or UnsupportedHeatTopology -- never a guess."""
        ...
