# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import json
from collections.abc import Mapping
from typing import Any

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

    @staticmethod
    def _canonical(answer: Mapping[str, object] | None) -> str:
        return json.dumps(answer, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _require(row: Mapping[str, Any] | None, *, context: str) -> Mapping[str, Any]:
        if row is None:
            raise LookupError(f"{context}: expected a row but got none")
        return row

    @classmethod
    @functools.cache
    def gate_answered_drafts(cls) -> GateAnsweredDraftBuilder:
        return GateAnsweredDraftBuilder()

    """The builder every answer shares. Stateless, so one instance serves."""
