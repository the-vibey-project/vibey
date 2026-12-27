# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `EngineHealthChanged` event: an engine's health as it was and as it became."""

from datetime import datetime
from typing import ClassVar

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.services.interfaces.engine_health_changed_draft_builder_interface import (
    EngineHealthChangedDraftBuilderInterface,
)


class EngineHealthChangedDraftBuilder(EngineHealthChangedDraftBuilderInterface):
    """An engine health write is a transition when a `TRACKED` value moved.

    `selected_count` and `cost_usd_cycle` are not tracked: selections are ledgered as
    `EngineSelected` and spend as the turn and budget events the meter sums. `auth_ok_at`
    and `conformance_at` count only through `auth_ok` and `conformance_ok`, so a routine
    re-check that only moves a timestamp is not a transition. A `CreditsExhausted` side
    carries no `resets_at` key at all: credits are not a rate limit.
    """

    TRACKED: ClassVar[tuple[str, ...]] = (
        "installed",
        "version",
        "conformance_ok",
        "auth_ok",
        "circuit",
        "capacity_state",
        "resets_at",
        "probe_next_at",
        "probe_attempt",
        "consecutive_fail",
        "ewma_failure",
    )

    def __init__(self, correlation: DeliveryCorrelationInterface | None = None) -> None:
        self._correlation = correlation if correlation is not None else DeliveryCorrelation()

    def state_of(self, record: EngineHealthRecord) -> dict[str, object]:
        state = self._raw(record)
        if record.capacity_state == "CreditsExhausted":
            del state["resets_at"]
        return state

    def changed(
        self, before: EngineHealthRecord | None, after: EngineHealthRecord
    ) -> tuple[str, ...]:
        if before is None:
            return self.TRACKED
        was, now = self._raw(before), self._raw(after)
        return tuple(name for name in self.TRACKED if was[name] != now[name])

    def build(
        self,
        *,
        before: EngineHealthRecord | None,
        after: EngineHealthRecord,
        cycle: int,
        phase: StoredPhase,
        produced_at: datetime,
    ) -> LedgerEventDraft:
        if not isinstance(phase, Phase):
            raise ValueError(
                f"project is in phase {phase.value!r}, which this vibey does not know; "
                "it will not ledger engine health in it"
            )
        changed = self.changed(before, after)
        if not changed:
            raise ValueError("no tracked engine health field changed")
        payload: dict[str, object] = {
            "engine_id": str(after.engine_id),
            "changed": list(changed),
            "before": None if before is None else self.state_of(before),
            "after": self.state_of(after),
        }
        return LedgerEventDraft(
            project_id=after.project_id,
            cycle=cycle,
            phase=phase,
            kind=EventKind.ENGINE_HEALTH_CHANGED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(after.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=produced_at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    def _raw(self, record: EngineHealthRecord) -> dict[str, object]:
        return {
            "installed": record.installed,
            "version": record.version,
            "conformance_ok": record.conformance_ok,
            "auth_ok": record.auth_ok_at is not None,
            "circuit": str(record.circuit),
            "capacity_state": record.capacity_state,
            "resets_at": None if record.resets_at is None else record.resets_at.isoformat(),
            "probe_next_at": (
                None if record.probe_next_at is None else record.probe_next_at.isoformat()
            ),
            "probe_attempt": record.probe_attempt,
            "consecutive_fail": record.consecutive_fail,
            "ewma_failure": record.ewma_failure,
        }
