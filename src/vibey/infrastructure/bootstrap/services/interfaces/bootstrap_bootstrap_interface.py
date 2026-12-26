# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapBootstrap` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, MutableMapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class BootstrapBootstrapInterface(Protocol):
    @staticmethod
    def bootstrap_initialized() -> bool:
        """Process-local state probe — useful for /api/health/ready endpoints."""
        ...

    @staticmethod
    def ensure_bootstrap(initialize: Callable[[], object] | None = None) -> None:
        """Lazy idempotent wrapper around v1 ``initialize_application``."""
        ...

    @staticmethod
    def load_local_settings(
        path: str | Path = ..., environ: MutableMapping[str, str] | None = None
    ) -> int:
        """Load env vars from an Azure-Functions-style ``local.settings.json``."""
        ...
