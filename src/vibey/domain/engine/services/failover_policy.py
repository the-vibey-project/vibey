# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime

from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.failover_cause import FailoverCause
from vibey.domain.engine.models.failover_kind import FailoverKind
from vibey.domain.engine.models.failover_plan import FailoverPlan
from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.failover_status import FailoverStatus
from vibey.domain.engine.services.interfaces.failover_policy_interface import (
    FailoverPolicyInterface,
)


class FailoverPolicy(FailoverPolicyInterface):
    """Plans failovers and reads their state from records. Pure."""

    def plan(
        self, state: EngineCapacity.CapacityState, *, now: datetime, settings: FailoverSettings
    ) -> FailoverPlan | None:
        if not settings.enabled:
            return None
        match state:
            case WindowExhausted(resets_at=resets_at):
                # resets_at only schedules the probe; the probe decides the handback.
                not_before = resets_at if resets_at is not None else now + settings.probe_interval
                cause = FailoverCause.WINDOW
            case CreditsExhausted():
                not_before = now + settings.probe_interval
                cause = FailoverCause.CREDITS
            case _:
                return None
        return FailoverPlan(
            target_engine=settings.target_engine,
            effort=settings.target_effort,
            cause=cause,
            probe_not_before=not_before,
        )

    def status(self, records: Iterable[FailoverRecord]) -> FailoverStatus:
        failover: FailoverRecord | None = None
        probe_ok: FailoverRecord | None = None
        last_probe: FailoverRecord | None = None
        handed_back = False
        for record in records:
            if not record.trusted:
                continue
            if record.kind is FailoverKind.FAILED_OVER:
                failover, probe_ok, last_probe, handed_back = record, None, None, False
            elif failover is None:
                continue
            elif record.kind is FailoverKind.PROBED:
                last_probe = record
                if (
                    probe_ok is None
                    and record.payload.get("ok") is True
                    and self._probed_the_exhausted_engine(failover, record)
                ):
                    probe_ok = record
            else:
                handed_back = True
        return FailoverStatus(
            active=failover is not None and not handed_back,
            failover=failover,
            probe_ok=probe_ok,
            last_probe=last_probe,
        )

    @staticmethod
    def _probed_the_exhausted_engine(failover: FailoverRecord, probe: FailoverRecord) -> bool:
        """When the failover names the engine that ran out, only a probe of that
        engine is evidence it answers again."""
        exhausted = failover.payload.get("from_engine")
        return exhausted is None or probe.payload.get("engine") == exhausted

    def outranks_completion(self, capacity: EngineCapacity.CapacityState) -> bool:
        """Whether this state overrides any completion claim made in the same turn:
        a capacity rejection always outranks a completion claim (CLAUDE.md)."""
        return isinstance(capacity, (WindowExhausted, CreditsExhausted))

    def read_rows(self, rows: Sequence[Mapping[str, object]]) -> tuple[FailoverRecord, ...]:
        """Reads stored rows into records; a kind this version does not know is skipped,
        as a newer vibey's row is kept but not interpreted (the ledger's own rule)."""
        known = {kind.value: kind for kind in FailoverKind}
        out: list[FailoverRecord] = []
        for row in rows:
            kind = known.get(str(row.get("kind")))
            at = row.get("at")
            payload = row.get("payload")
            if kind is None or not isinstance(at, str) or not isinstance(payload, Mapping):
                continue
            out.append(
                FailoverRecord(
                    kind=kind,
                    at=datetime.fromisoformat(at),
                    payload=dict(payload),
                    trusted=row.get("trusted", True) is True,
                )
            )
        return tuple(out)
