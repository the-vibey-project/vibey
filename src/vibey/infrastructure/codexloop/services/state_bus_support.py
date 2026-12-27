# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path

from vibey.infrastructure.codexloop.services.interfaces.state_bus_support_interface import (
    StateBusSupportInterface,
)


class StateBusSupport(StateBusSupportInterface):
    """Minimal run-state bus: read ``state.json`` for ``watch`` / status helpers."""

    @staticmethod
    def read_state(path: Path) -> dict[str, object]:
        """Return parsed state.json, or ``{}`` if missing/invalid. Never raises."""
        try:
            if not path.is_file():
                return {}
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            return {}
        return {}

    @staticmethod
    def watch_state(path: Path) -> dict[str, object]:
        """Alias for :func:`read_state` — one-shot snapshot for ``watch``."""
        return StateBusSupport.read_state(path)
