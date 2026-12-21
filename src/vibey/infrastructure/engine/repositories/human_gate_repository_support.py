# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import json
from collections.abc import Mapping
from typing import Final

import asyncpg

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.infrastructure.engine.repositories.gate_answered_draft_builder import (
    GateAnsweredDraftBuilder,
)
from vibey.infrastructure.engine.repositories.interfaces.human_gate_repository_support_interface import (
    HumanGateRepositorySupportInterface,
)


class HumanGateRepositorySupport(HumanGateRepositorySupportInterface):
    """Postgres-backed human gates (ADR-0009): raised by a parked job, answered once.

    An answer is a compare-and-set on `answered_at IS NULL` in one transaction that:

    1. writes the answer, who gave it and the id of the request that gave it -- only while
       the gate is still open, so of two answers racing for one gate exactly one lands;
    2. appends one `GateAnswered` event on the same connection, so a gate is never answered
       without its record, and a refused or replayed answer writes none;
    3. returns the gate's job to `ready` and notifies the workers -- or, for a `defect` gate
       answered `abandon`, cancels it, so a job a person chose to stop is never claimed again
       (domain/defect.py). The `GateAnswered` event is the record of that choice.

    When the gate was not open, nothing is written. The same request replayed with the same
    answer is a no-op success (`GateAnswerOutcome.replayed`); any other answer is refused
    with `GateAlreadyAnswered`, and a gate that does not exist with `UnknownGate`. The
    application role holds `UPDATE` on `human_gate`, `SELECT` on `project` and `INSERT` on
    the ledger (`ledger_guard.APP_ROLE_GRANTS`): everything this needs, and the ledger stays
    append-only.
    """

    _ANSWER_ONCE: Final = """
UPDATE human_gate SET
    answer = $2::jsonb, answered_at = now(), answered_by = $3, answer_request_id = $4
WHERE gate_id = $1 AND answered_at IS NULL
RETURNING *
"""

    _PROJECT: Final = "SELECT * FROM project WHERE id = $1"

    _READY: Final = """
UPDATE job SET state = 'ready', run_after = greatest(run_after, now()), updated_at = now()
WHERE id = $1 AND state = 'awaiting_human'
"""

    _CANCEL: Final = """
UPDATE job SET state = 'cancelled', updated_at = now()
WHERE id = $1 AND state = 'awaiting_human'
"""

    @staticmethod
    def _canonical(answer: Mapping[str, object] | None) -> str:
        return json.dumps(answer, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _require(row: asyncpg.Record | None, *, context: str) -> asyncpg.Record:
        if row is None:
            raise LookupError(f"{context}: expected a row but got none")
        return row

    @staticmethod
    def _row_to_record(row: asyncpg.Record) -> HumanGateRecord:
        return HumanGateRecord(
            gate_id=row["gate_id"],
            project_id=row["project_id"],
            job_id=row["job_id"],
            kind=row["kind"],
            prompt=row["prompt"],
            options=tuple(json.loads(row["options"])),
            default_answer=row["default_answer"],
            answer=json.loads(row["answer"]) if row["answer"] is not None else None,
            raised_at=row["raised_at"],
            timeout_at=row["timeout_at"],
            answered_at=row["answered_at"],
            answered_by=row["answered_by"],
            answer_request_id=row["answer_request_id"],
        )

    @classmethod
    @functools.cache
    def gate_answered_drafts(cls) -> GateAnsweredDraftBuilder:
        return GateAnsweredDraftBuilder()

    """The builder every answer shares. Stateless, so one instance serves."""
