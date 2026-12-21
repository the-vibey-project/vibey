# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from vibey.infrastructure.gh.models.billing_ledger_snapshot import BillingLedgerSnapshot
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.interfaces.billing_ledger_reader_interface import (
    BillingLedgerReaderInterface,
)


class BillingLedgerReader(BillingLedgerReaderInterface):
    """Reads a core ledger export without treating absent data as zero spend."""

    def read(self, path: Path) -> BillingLedgerSnapshot:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            return BillingLedgerSnapshot(
                usage=BillingUsage(),
                problems=(f"billing ledger unavailable at {path}: {exc}",),
            )
        events: list[Mapping[str, object]] = []
        problems: list[str] = []
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                problems.append(f"billing ledger line {number}: invalid JSON ({exc.msg})")
                continue
            if isinstance(value, Mapping) and "shard" in value:
                continue
            if not isinstance(value, Mapping):
                problems.append(f"billing ledger line {number}: expected an object")
                continue
            events.append(value)
        if not events:
            if lines and not problems:
                problems.append("billing ledger contains no event records")
            return BillingLedgerSnapshot(usage=BillingUsage(), problems=tuple(problems))
        usage = self._usage(events)
        return BillingLedgerSnapshot(usage=usage, problems=tuple(problems))

    @classmethod
    def _usage(cls, events: list[Mapping[str, object]]) -> BillingUsage:
        dollars = 0.0
        spend_events = 0
        turn_completed_events = 0
        budget_turns = 0
        phase_transitions = 0
        capacity_rejections = 0
        handoffs = 0
        tools = 0
        files = 0
        artifacts = 0
        moments: list[datetime] = []
        for event in events:
            kind = str(event.get("kind", ""))
            payload = event.get("payload")
            body = payload if isinstance(payload, Mapping) else {}
            if kind == "TurnCompleted":
                spend_events += 1
                turn_completed_events += 1
                dollars += cls._number(body.get("cost_usd"))
            elif kind == "BudgetSpent":
                spend_events += 1
                dollars += cls._number(body.get("dollars"))
                turns = body.get("turns")
                if isinstance(turns, int) and not isinstance(turns, bool):
                    budget_turns += turns
            elif kind == "PhaseTransitioned":
                phase_transitions += 1
            elif kind == "CapacityRejected":
                capacity_rejections += 1
            elif kind == "HandoffInitiated":
                handoffs += 1
            elif kind == "ToolInvoked":
                tools += 1
            elif kind == "FileEdited":
                files += 1
            elif kind == "ArtifactProduced":
                artifacts += 1
            moment = cls._moment(event.get("produced_at"))
            if moment is not None:
                moments.append(moment)
        elapsed = (max(moments) - min(moments)).total_seconds() if moments else None
        return BillingUsage(
            elapsed_seconds=elapsed,
            dollars=dollars if spend_events else None,
            turn_completed_events=turn_completed_events,
            budget_turns=budget_turns,
            ledger_events=len(events),
            phase_transition_events=phase_transitions,
            capacity_rejections=capacity_rejections,
            handoffs=handoffs,
            tool_invocations=tools,
            file_edits=files,
            artifacts_produced=artifacts,
        )

    @staticmethod
    def _number(value: object) -> float:
        return (
            float(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0.0
        )

    @staticmethod
    def _moment(value: object) -> datetime | None:
        if not isinstance(value, str):
            return None
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
        return moment if moment.tzinfo is not None and moment.utcoffset() is not None else None
