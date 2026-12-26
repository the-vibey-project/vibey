# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The recorder a benchmark lane is given (#1020). Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)


@runtime_checkable
class SurfaceBenchmarkRecorderInterface(SurfaceLedgerRecorderInterface, Protocol):
    """A recorder that writes nothing: a benchmark request belongs to no project."""
