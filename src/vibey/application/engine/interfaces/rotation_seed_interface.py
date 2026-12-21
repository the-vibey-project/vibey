# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a BUILD job's next engine is told about the session it replaces.

Mirrors `vibey/application/rotation_seed.py` (ADR-0016). Interfaces declare; they never
consume. `RotationSeed` is the declared shape of the answer, so it lives here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.application.engine.dto import HumanGateRequest, JobRecord
from vibey.domain.engine.engine import EngineId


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


@runtime_checkable
class RotationSeedServiceInterface(Protocol):
    async def seed(
        self, job: JobRecord, *, worktree_path: Path, engine_id: EngineId
    ) -> RotationSeed | None:
        """The seed for `job` when `engine_id` takes it over from a different engine (a
        capacity rejection, an engine failover or an engine failure rotated it), else None.
        The project's complete BUILD ledger is written to
        `<worktree>/.vibey/handoff/ledger.jsonl` and the brief is verified by the no-loss
        gate; a gate that ends in HUMAN is a `gate`, never a silent partial."""
        ...
