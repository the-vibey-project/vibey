# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Discards every line, so writing logs is not part of what a benchmark times (#1020)."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.engine.services.interfaces.surface_benchmark_logger_interface import (
    SurfaceBenchmarkLoggerInterface,
)


class SurfaceBenchmarkLogger(SurfaceBenchmarkLoggerInterface):
    def bind(self, **kwargs: Any) -> SurfaceBenchmarkLogger:
        return self

    def debug(self, event: str, **kwargs: Any) -> None:
        return

    def info(self, event: str, **kwargs: Any) -> None:
        return

    def warning(self, event: str, **kwargs: Any) -> None:
        return

    def error(self, event: str, **kwargs: Any) -> None:
        return
