# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.pressure_sampler_interface import (
        PressureSamplerInterface,
    )


@runtime_checkable
class PressureSamplersInterface(Protocol):
    """Chooses the sampler that can read a machine."""

    def for_platform(self, platform_name: str = "") -> PressureSamplerInterface:
        """The sampler for `platform_name`, else for this interpreter's own platform."""
        ...
