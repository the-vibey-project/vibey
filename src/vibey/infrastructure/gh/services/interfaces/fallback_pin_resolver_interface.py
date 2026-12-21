# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.fallback_pin import FallbackPin
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class FallbackPinResolverInterface(Protocol):
    """Decides the fallback pin for one repository's configuration."""

    def resolve(self, cfg: GhConfig) -> FallbackPin:
        """The pin `cfg` asks for, or a floating install with the reason it floats."""
        ...
