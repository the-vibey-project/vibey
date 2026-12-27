# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ETERNITY ledger recorder; interfaces declare, never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.eternity_recorder_interface import (
    EternityRecorderInterface,
)


@runtime_checkable
class EternityLedgerRecorderInterface(EternityRecorderInterface, Protocol):
    """One `EternityBackedOff` event per back-off."""
