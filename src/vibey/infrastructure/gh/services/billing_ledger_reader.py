# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import math
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from vibey.infrastructure.gh.models.billing_ledger_snapshot import BillingLedgerSnapshot
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.interfaces.billing_ledger_reader_interface import (
    BillingLedgerReaderInterface,
)


class BillingLedgerReader(BillingLedgerReaderInterface):
    """Reads a core ledger export without treating absent data as zero spend.

    Beside the paid lane's dollars it measures the local lane in generation-seconds, the
    server's own compute. No exchange rate joins the two.
    """

    def read(self, path: Path, *, cycle: int | None = None) -> BillingLedgerSnapshot:
        """Measure the export at `path`; with `cycle`, only that cycle's records, which is
        the span `vibey cost` totals."""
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
        if cycle is not None and events:
            events, scoped = self._of_cycle(events, cycle)
            problems.extend(scoped)
        if not events:
            if lines and not problems:
                problems.append("billing ledger contains no event records")
            return BillingLedgerSnapshot(usage=BillingUsage(), problems=tuple(problems))
        usage = self._usage(events)
        problems.extend(self._untimed_local_turns(events))
        return BillingLedgerSnapshot(usage=usage, problems=tuple(problems))

    @staticmethod
    def _of_cycle(
        events: list[Mapping[str, object]], cycle: int
    ) -> tuple[list[Mapping[str, object]], list[str]]:
        """The records of `cycle`, and what kept others out of the question. A record that
        names no cycle cannot be placed, so it is counted aloud rather than assumed."""
        unplaced = sum(type(event.get("cycle")) is not int for event in events)
        problems = (
            [
                f"billing ledger: {unplaced} record(s) carry no cycle and are left out of"
                f" cycle {cycle}"
            ]
            if unplaced
            else []
        )
        kept = [e for e in events if type(e.get("cycle")) is int and e.get("cycle") == cycle]
        if not kept:
            problems.append(f"billing ledger has no record for cycle {cycle}")
        return kept, problems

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
        generation_ms = 0.0
        timed_turns = 0
        moments: list[datetime] = []
        for event in events:
            kind = str(event.get("kind", ""))
            payload = event.get("payload")
            body = payload if isinstance(payload, Mapping) else {}
            if kind == "TurnCompleted":
                spend_events += 1
                turn_completed_events += 1
                dollars += cls._number(body.get("cost_usd"))
                timed = cls._generation_ms(body.get("server_timings"))
                if timed is not None:
                    generation_ms += timed
                    timed_turns += 1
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
            generation_seconds=generation_ms / 1000 if timed_turns else None,
        )

    @classmethod
    def _untimed_local_turns(cls, events: list[Mapping[str, object]]) -> list[str]:
        """Say how many local turns carried no server timings, rather than guessing them.

        A local turn is a `TurnCompleted` carrying `model_ms` or `server_timings`: only a
        local runner writes those fields.
        """
        local: list[Mapping[str, object]] = []
        for event in events:
            payload = event.get("payload")
            if (
                str(event.get("kind", "")) == "TurnCompleted"
                and isinstance(payload, Mapping)
                and ("model_ms" in payload or "server_timings" in payload)
            ):
                local.append(payload)
        timed = sum(cls._generation_ms(body.get("server_timings")) is not None for body in local)
        if len(local) == timed:
            return []
        return [
            f"billing ledger: {len(local) - timed} of {len(local)} local turn(s) carry no server"
            " timings (Ollama's OpenAI-compatible endpoint reports none), so generation_seconds"
            f" covers {timed}"
        ]

    @staticmethod
    def _generation_ms(value: object) -> float | None:
        """The server's own compute for one turn, `prompt_ms + predicted_ms`, or `None`."""
        if not isinstance(value, Mapping):
            return None
        total = 0.0
        for key in ("prompt_ms", "predicted_ms"):
            part = value.get(key)
            if (
                isinstance(part, bool)
                or not isinstance(part, int | float)
                or not math.isfinite(part)
                or part < 0
            ):
                return None
            total += part
        return total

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
