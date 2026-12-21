# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)


@runtime_checkable
class PostgresHumanGateRepositoryInterface(HumanGateRepositoryInterface, Protocol):
    """Raises gates, and answers each once: a compare-and-set on `answered_at IS NULL`
    and its `GateAnswered` event in one transaction."""
