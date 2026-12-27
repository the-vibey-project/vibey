# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Aks` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AksInterface(Protocol):
    @staticmethod
    def install_sigterm_handler(stop_event: threading.Event) -> None:
        """Register SIGTERM handler that sets *stop_event* for graceful drain."""
        ...

    @staticmethod
    def setup_async_sigterm_handler() -> asyncio.Event:
        """Return an asyncio.Event set on SIGTERM."""
        ...

    @staticmethod
    def build_info() -> dict[str, str | None]:
        """Return version/build metadata from downward-API or CI env vars."""
        ...

    @staticmethod
    def keda_metric_value(name: str = ...) -> float:
        """Scalar metric for KEDA metrics-api scaler (from counters snapshot)."""
        ...

    @staticmethod
    def mount_build_info_route(app: Any, path: str = ...) -> None:
        """Mount a FastAPI route returning :func:`build_info`."""
        ...

    @staticmethod
    def pod_context_extra() -> dict[str, str | None]:
        """Correlation/log extras from Kubernetes downward API env vars."""
        ...
