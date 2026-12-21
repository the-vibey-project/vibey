# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SocialSignals` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class SocialSignalsInterface(Protocol):
    @staticmethod
    def render(cfg: GhConfig) -> str:
        """The whole section, or an empty string when the surface is not opted in."""
        ...

    @staticmethod
    def inject(site_dir: str | Path, cfg: GhConfig) -> bool:
        """Splice the section into the landing page before the funding footer or </body>."""
        ...
