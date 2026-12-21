# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.services.interfaces.step_summary_interface import StepSummaryInterface
from vibey.infrastructure.gh.services.turn_outcome import TurnOutcome


class StepSummary(StepSummaryInterface):
    """Turns one step's outcomes and readings into the numbers the verdict reads."""

    @staticmethod
    def percentile(values: Sequence[float], share: float) -> float | None:
        if not values:
            return None
        ordered = sorted(values)
        rank = share * (len(ordered) - 1)
        low = int(rank)
        high = min(low + 1, len(ordered) - 1)
        return round(ordered[low] + (ordered[high] - ordered[low]) * (rank - low), 2)

    @staticmethod
    def error_kind(status: int) -> str:
        """A failed turn, named by what the runner did: refused it, never answered, or other."""
        if status == 400:
            return "refused (400)"
        if status == 0:
            return "no answer"
        return f"status {status}"

    @classmethod
    def build(
        cls,
        parallel: int,
        num_ctx: int,
        outcomes: Sequence[TurnOutcome],
        memory: Mapping[str, Any],
        facts_before: Mapping[str, Any],
        facts_after: Mapping[str, Any],
        settings: Mapping[str, str],
    ) -> dict[str, Any]:
        ok = [outcome for outcome in outcomes if outcome.ok]
        wall = max((o.ended_s for o in outcomes), default=0.0) - min(
            (o.started_s for o in outcomes), default=0.0
        )
        per_worker_end: dict[int, float] = {}
        for outcome in outcomes:
            per_worker_end[outcome.worker] = max(
                per_worker_end.get(outcome.worker, 0.0), outcome.ended_s
            )
        busy_end = min(per_worker_end.values()) if len(per_worker_end) == parallel else wall
        busy_ok = [o for o in ok if o.ended_s <= busy_end]
        errors = Counter(cls.error_kind(o.status) for o in outcomes if not o.ok)

        def delta(key: str) -> int:
            return int(facts_after.get(key, 0) or 0) - int(facts_before.get(key, 0) or 0)

        def rate(count: float, seconds: float, scale: float = 1.0) -> float:
            return round(count / seconds * scale, 2) if seconds > 0 else 0.0

        return {
            "parallel": parallel,
            "num_ctx": num_ctx,
            "settings": dict(settings),
            "turns": len(outcomes),
            "ok": len(ok),
            "errors": dict(errors),
            "done_reasons": dict(Counter(o.done_reason for o in ok)),
            "wall_s": round(wall, 1),
            "throughput_turns_per_hour": rate(len(ok), wall, 3600),
            "busy_window_s": round(busy_end, 1),
            "busy_throughput_turns_per_hour": rate(len(busy_ok), busy_end, 3600),
            "output_tokens_per_s": rate(sum(o.output_tokens for o in ok), wall),
            "prompt_tokens_per_s": rate(sum(o.prompt_tokens for o in ok), wall),
            "latency_p50_s": cls.percentile([o.wall_s for o in ok], 0.50),
            "latency_p95_s": cls.percentile([o.wall_s for o in ok], 0.95),
            "cold_latency_p50_s": cls.percentile(
                [o.wall_s for o in ok if o.first_in_segment], 0.50
            ),
            # How much of each recorded prompt the replay carried: the corpus's own
            # fidelity, measured by the runner's token count rather than estimated.
            "prompt_vs_recorded_p50": cls.percentile(
                [o.prompt_tokens / o.recorded_input_tokens for o in ok if o.recorded_input_tokens],
                0.50,
            ),
            "memory": dict(memory),
            "server": {
                "n_slots": facts_after.get("n_slots"),
                "n_ctx_slot": facts_after.get("n_ctx_slot"),
                "kv_cells": facts_after.get("kv_cells"),
                "buffers": facts_after.get("buffers"),
                "log_readable": bool(facts_after.get("readable")),
                "loads_during": delta("loads"),
                "truncations_during": delta("truncations"),
                "shifts_during": delta("shifts"),
                "overflows_during": delta("overflows"),
                "device_failures_during": delta("device_failures"),
            },
            "outcomes": [outcome.as_dict() for outcome in outcomes],
        }

    @staticmethod
    def agreement(step: Mapping[str, Any], baseline: Mapping[str, Any]) -> dict[str, Any]:
        """How often this step's answers match the baseline's, turn by turn."""
        base = {o["turn_id"]: o for o in baseline.get("outcomes", []) if not o["error"]}
        both = [
            (o, base[o["turn_id"]])
            for o in step.get("outcomes", [])
            if not o["error"] and o["turn_id"] in base
        ]
        if not both:
            return {"compared": 0, "structural": None, "exact": None}
        return {
            "compared": len(both),
            "structural": round(
                sum(a["signature"] == b["signature"] for a, b in both) / len(both), 4
            ),
            "exact": round(sum(a["exact"] == b["exact"] for a, b in both) / len(both), 4),
        }
