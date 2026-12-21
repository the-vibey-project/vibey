# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

from vibey.infrastructure.engine.repositories.gate_withdrawn_draft_builder import (
    GateWithdrawnDraftBuilder,
)
from vibey.infrastructure.engine.repositories.interfaces.project_abandonment_store_support_interface import (
    ProjectAbandonmentStoreSupportInterface,
)


class ProjectAbandonmentStoreSupport(ProjectAbandonmentStoreSupportInterface):
    """Postgres-backed abandonment (`vibey abandon`): a project moved into abandoned with
    everything it stops, in one transaction.

    The transaction:

    1. locks the project's row `FOR NO KEY UPDATE`, so two abandonments of one project
       serialise and the second reads the phase the first left. `NO KEY` because only
       `phase` and `updated_at` change: the `KEY SHARE` an event or a job takes on the row
       through its foreign key is never blocked, so a running worker keeps writing its
       ledger until its job is cancelled under it;
    2. asks the pure policy (`domain/abandonment.py`) whether the phase machine allows the
       move. A project already abandoned is a no-op that writes nothing; a done project, or
       one in a phase with no edge to abandoned, is refused;
    3. withdraws every open gate of the project: the row records the withdrawal as its
       answer, by whom and under a request id naming the abandonment, on the same
       compare-and-set `answered_at IS NULL` that `vibey answer` uses -- so of an answer
       and an abandonment racing for one gate exactly one lands, and a later answer is
       refused as a second one. Gates first, then jobs: `vibey answer` locks a gate and
       then its job, so taking them in the same order can never deadlock with it;
    4. cancels every unsettled job -- ready, leased, awaiting a person or awaiting capacity
       -- and clears its lease, so a worker still running one finds its lease gone: its
       heartbeat, ack, nack or park matches no row, and nothing it reports revives the job;
    5. moves the phase through the project repository's own guarded compare-and-set, whose
       `PhaseTransitioned` carries the reason, `by`, `account` and the ids of every job and
       gate it stopped, and appends one `GateWithdrawn` per withdrawn gate.

    All of it is database time: `now()` is the transaction's start, so the move, its event,
    every gate's `answered_at` and every cancelled job's `updated_at` are one instant. The
    application role holds `UPDATE` on `project`, `job` and `human_gate` and `INSERT` on the
    ledger (`ledger_guard.APP_ROLE_GRANTS`): everything this needs, and the ledger stays
    append-only -- nothing here updates or deletes an event, and no row is deleted.
    """

    _PROJECT: Final = "SELECT * FROM project WHERE id = $1"

    _LOCK_PROJECT: Final = "SELECT * FROM project WHERE id = $1 FOR NO KEY UPDATE"

    _UNSETTLED: Final = """
SELECT * FROM job
WHERE project_id = $1 AND state::text = ANY($2::text[])
ORDER BY created_at ASC, id ASC
"""

    _LOCK_UNSETTLED: Final = _UNSETTLED + "FOR UPDATE"

    _CANCEL: Final = """
UPDATE job SET
    state = 'cancelled', lease_owner = NULL, lease_expires_at = NULL, updated_at = now()
WHERE id = ANY($1::uuid[])
"""

    _OPEN_GATES: Final = """
SELECT * FROM human_gate
WHERE project_id = $1 AND answered_at IS NULL
ORDER BY raised_at ASC, gate_id ASC
"""

    _WITHDRAW: Final = """
UPDATE human_gate SET
    answer = $2::jsonb, answered_at = now(), answered_by = $3, answer_request_id = $4
WHERE project_id = $1 AND answered_at IS NULL
RETURNING *
"""

    @classmethod
    @functools.cache
    def gate_withdrawn_drafts(cls) -> GateWithdrawnDraftBuilder:
        return GateWithdrawnDraftBuilder()

    """The builder every abandonment shares. Stateless, so one instance serves."""
