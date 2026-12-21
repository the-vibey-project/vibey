# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

import asyncpg

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.job import Job, StoredJobState
from vibey.domain.engine.services.phase_support import PhaseSupport, StoredPhase
from vibey.infrastructure.engine.repositories.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)


class JobRowMapper(JobRowMapperInterface):
    """Maps one `job` row to a `JobRecord`.

    Two readings, chosen at construction. The worker path is strict: `claim`, `get`
    and every other `PostgresJobRepository` read take `Phase(...)` and `JobState(...)`
    as they always did, so a row this vibey cannot vouch for fails loudly instead of
    being handed on. The claim additionally never selects such a row (its phase filter),
    so a worker is never given one. `vibey queue list` and the priority store read
    forward-compatibly (vibey#287): a value a newer vibey wrote comes back as its stored
    text, so one row this vibey predates cannot make the queue unreadable.
    """

    def __init__(
        self,
        *,
        lenient: bool,
        states: StoredValueParserInterface[JobState, UnrecognizedJobState] = Job.JOB_STATE_PARSER,
        phases: StoredValueParserInterface[Phase, UnrecognizedPhase] = PhaseSupport.PHASE_PARSER,
    ) -> None:
        self._lenient = lenient
        self._states = states
        self._phases = phases

    def state(self, raw: str) -> StoredJobState:
        return self._states.parse(raw) if self._lenient else JobState(raw)

    def phase(self, raw: str) -> StoredPhase:
        return self._phases.parse(raw) if self._lenient else Phase(raw)

    def to_record(self, row: asyncpg.Record) -> JobRecord:
        return JobRecord(
            id=row["id"],
            project_id=row["project_id"],
            cycle=row["cycle"],
            phase=self.phase(row["phase"]),
            kind=row["kind"],
            state=self.state(row["state"]),
            priority=row["priority"],
            work_item_id=row["work_item_id"],
            payload=json.loads(row["payload"]),
            requirement=json.loads(row["requirement"]),
            idempotency_key=row["idempotency_key"],
            attempts=row["attempts"],
            max_attempts=row["max_attempts"],
            run_after=row["run_after"],
            lease_owner=row["lease_owner"],
            lease_expires_at=row["lease_expires_at"],
            assigned_engine=row["assigned_engine"],
            last_error=json.loads(row["last_error"]) if row["last_error"] is not None else None,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            bump_seq=row["bump_seq"],
            bump_named=row["bump_named"],
        )
