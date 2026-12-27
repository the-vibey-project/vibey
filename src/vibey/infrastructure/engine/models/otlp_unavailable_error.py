# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.vibey_error import VibeyError

if TYPE_CHECKING:
    pass


class OtlpUnavailableError(VibeyError):
    """The exporter is switched on but cannot be built: its package is missing, or its
    headers are malformed. The caller logs it and runs without export; it never stops a
    worker."""
