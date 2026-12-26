# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.phase_support import PhaseSupport


class ProjectRowMapper:
    """Turns one `project` row into a `ProjectRecord`, one way for every reader.

    `phase` is a Postgres enum a newer vibey widens with a migration, so it is read
    forward-compatibly (vibey#287): a phase this vibey does not know comes back as
    an `UnrecognizedPhase`, never a `ValueError`. Reading the project must never be
    what takes a worker down; deciding not to work on it is the caller's job, and
    the claim already refuses every job of such a project.
    """

    def __init__(
        self,
        phases: StoredValueParserInterface[Phase, UnrecognizedPhase] = PhaseSupport.PHASE_PARSER,
    ) -> None:
        self._phases = phases

    def to_record(self, row: Mapping[str, Any]) -> ProjectRecord:
        # asyncpg hands a jsonb column back as text, the ORM seam already decoded.
        config = row["config"]
        return ProjectRecord(
            project_id=row["id"],
            name=row["name"],
            repo_path=Path(row["repo_path"]),
            phase=self._phases.parse(row["phase"]),
            cycle=row["cycle"],
            max_cycles=row["max_cycles"],
            config=json.loads(config) if isinstance(config, str) else dict(config),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
