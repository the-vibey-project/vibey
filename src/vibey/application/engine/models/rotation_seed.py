# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a BUILD job's next engine is told about the session it replaces.

Mirrors `vibey/application/rotation_seed.py` (ADR-0016). Interfaces declare; they never
consume. `RotationSeed` is the declared shape of the answer, so it lives here.
"""

from __future__ import annotations

from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@dataclass(frozen=True, slots=True)
class RotationSeed:
    """A gate-verified seed for the engine taking a job over, or the gate that replaces it."""

    prompt: str = ""
    """The rendered `HandoffBrief`, to go before the item's own prompt. Empty with a gate."""
    previous_engine: str = ""
    gate_mode: str = ""
    gate_attempts: int = 0
    gate: HumanGateRequest | None = None
    """Set when the no-loss gate failed even in full-transcript mode: the job parks on it."""
