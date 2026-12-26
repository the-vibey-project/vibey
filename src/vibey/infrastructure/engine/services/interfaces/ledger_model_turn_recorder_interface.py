# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerModelTurnRecorder` offers: the turn seam, kept on a ledger."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.model_turn_recorder_interface import (
    ModelTurnRecorderInterface,
)


@runtime_checkable
class LedgerModelTurnRecorderInterface(ModelTurnRecorderInterface, Protocol):
    """`ModelTurnRecorderInterface`, bound to one project's ledger."""
