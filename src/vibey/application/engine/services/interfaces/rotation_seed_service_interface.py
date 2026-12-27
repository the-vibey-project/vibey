# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.rotation_seed import RotationSeed
    from vibey.domain.engine.models.engine_id import EngineId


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
