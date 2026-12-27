# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The handoff store in memory, and the phase views over the in-memory ledger.

The phase views are the production classes over `InMemoryLedgerRepository`, so a test
exercises the real translation rather than a copy of it.
"""

import json
from collections.abc import Mapping
from uuid import UUID

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.repositories.postgres_design_ledger import PostgresDesignLedger
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger


class InMemoryHandoffStore:
    """Implements `HandoffStoreInterface`, and reads back as the PostgreSQL class does."""

    def __init__(self) -> None:
        self._envelopes: dict[UUID, HandoffEnvelope] = {}

    @property
    def envelopes(self) -> list[HandoffEnvelope]:
        return list(self._envelopes.values())

    async def record(self, envelope: HandoffEnvelope) -> UUID:
        if envelope.handoff_id in self._envelopes:
            raise ValueError(f"handoff {envelope.handoff_id} is already recorded")
        if envelope.ledger_ref.to_seq < envelope.ledger_ref.from_seq:
            raise ValueError("handoff range ends before it starts")
        self._envelopes[envelope.handoff_id] = envelope
        return envelope.handoff_id

    async def get(self, handoff_id: UUID) -> Mapping[str, object] | None:
        envelope = self._envelopes.get(handoff_id)
        return None if envelope is None else self._row(envelope)

    async def list_for_pair(
        self, project_id: UUID, *, from_engine: str | None, to_engine: str
    ) -> tuple[Mapping[str, object], ...]:
        return tuple(
            self._row(e)
            for e in self._envelopes.values()
            if e.project_id == project_id
            and e.to_engine.value == to_engine
            and (None if e.from_engine is None else e.from_engine.value) == from_engine
        )

    @staticmethod
    def _row(envelope: HandoffEnvelope) -> Mapping[str, object]:
        return {
            "handoff_id": envelope.handoff_id,
            "project_id": envelope.project_id,
            "cycle": envelope.cycle,
            "phase": envelope.phase.value,
            "from_engine": None if envelope.from_engine is None else envelope.from_engine.value,
            "to_engine": envelope.to_engine.value,
            "reason": envelope.reason.value,
            "from_seq": envelope.ledger_ref.from_seq,
            "to_seq": envelope.ledger_ref.to_seq,
            "range_digest": envelope.ledger_ref.digest,
            "envelope": json.loads(PostgresHandoffRepository.envelope_to_json(envelope)),
            "gate_mode": envelope.gate.mode.value,
            "gate_attempts": envelope.gate.attempts,
            "gate_violations": json.loads(
                PostgresHandoffRepository.violations_to_json(envelope.gate)
            ),
            "accepted": envelope.gate.ok,
        }


class LedgerViews:
    """The production phase views, wired over a ledger a test can read."""

    @staticmethod
    def build(ledger: InMemoryLedgerRepository) -> PostgresBuildLedger:
        return PostgresBuildLedger(ledger)

    @staticmethod
    def design(ledger: InMemoryLedgerRepository) -> PostgresDesignLedger:
        return PostgresDesignLedger(ledger)

    @staticmethod
    def review(ledger: InMemoryLedgerRepository) -> PostgresReviewLedger:
        return PostgresReviewLedger(ledger)

    @staticmethod
    def deploy_design(ledger: InMemoryLedgerRepository) -> PostgresReviewLedger:
        return PostgresReviewLedger(ledger, phase=Phase.DEPLOY_DESIGN)

    @staticmethod
    def deploy_execute(ledger: InMemoryLedgerRepository) -> PostgresReviewLedger:
        return PostgresReviewLedger(ledger, phase=Phase.DEPLOY_EXECUTE)

    @staticmethod
    def deploy_review(ledger: InMemoryLedgerRepository) -> PostgresReviewLedger:
        return PostgresReviewLedger(ledger, phase=Phase.DEPLOY_REVIEW)
