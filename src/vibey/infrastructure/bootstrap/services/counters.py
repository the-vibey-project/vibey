# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import threading

from vibey.infrastructure.bootstrap.services.interfaces.counters_interface import CountersInterface


class Counters(CountersInterface):
    """Best-effort process-local counters.

    Used by the alerts dispatcher, tracing decorator, OpenAI tracker, etc. to
    record observability events without taking a hard dependency on any metrics
    backend. The values are surfaced via ``counter_snapshot()`` and the metrics
    endpoint in ``vibey.infrastructure.bootstrap.services.metrics``.
    """

    _lock = threading.Lock()

    _counters: dict[str, int] = {}

    @staticmethod
    def bump_counter(name: str, n: int = 1) -> None:
        """Thread-safe increment. Never raises."""
        if not isinstance(name, str) or not name:
            return
        try:
            with Counters._lock:
                Counters._counters[name] = Counters._counters.get(name, 0) + int(n)
        except Exception:
            pass

    @staticmethod
    def counter_snapshot() -> dict[str, int]:
        """Return a copy of the counter map."""
        with Counters._lock:
            return dict(Counters._counters)

    @staticmethod
    def _reset_counters() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError("_reset_counters is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1")
        with Counters._lock:
            Counters._counters.clear()
