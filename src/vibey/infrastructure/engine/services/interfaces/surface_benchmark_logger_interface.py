# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The logger a benchmark lane is given (#1020). Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface


@runtime_checkable
class SurfaceBenchmarkLoggerInterface(LoggerInterface, Protocol):
    """A logger that discards, so writing log lines is not part of what is timed."""
