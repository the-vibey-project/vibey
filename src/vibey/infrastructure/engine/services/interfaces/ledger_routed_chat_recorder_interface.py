# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of the ledger-backed routed-chat recorder. Declares only."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.routed_chat_recorder_interface import (
    RoutedChatRecorderInterface,
)


@runtime_checkable
class LedgerRoutedChatRecorderInterface(RoutedChatRecorderInterface, Protocol):
    """Records each routed answer in the running job's project ledger."""
