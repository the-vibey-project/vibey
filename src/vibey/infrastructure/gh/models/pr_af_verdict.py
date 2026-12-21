# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.services.pr_af import PrAf


@dataclass(frozen=True)
class PrAfVerdict:
    """What one pr-af execution decided, or why it decided nothing."""

    passed: bool | None
    findings: int = 0
    event: str = ""
    reason: str = ""
    cost_usd: float = 0.0
    duration_seconds: float = 0.0
    budget_exhausted: bool = False

    @classmethod
    def from_result(cls, result: Mapping[str, Any]) -> PrAfVerdict:
        summary = result.get("summary")
        summary = summary if isinstance(summary, Mapping) else {}
        review = result.get("review")
        review = review if isinstance(review, Mapping) else {}
        event = str(review.get("event") or "")
        cost = PrAf._as_float(summary.get("cost_usd"))
        duration = PrAf._as_float(summary.get("duration_seconds"))
        exhausted = bool(summary.get("budget_exhausted", False))
        if "blocking_count" not in summary:
            return cls(
                None,
                0,
                event,
                "pr-af returned a summary without its blocking count",
                cost,
                duration,
                exhausted,
            )
        blocking = PrAf._as_int(summary.get("blocking_count"))
        if exhausted:
            return cls(
                None,
                blocking,
                event,
                "pr-af stopped at its budget cap before it could finish",
                cost,
                duration,
                True,
            )
        if blocking > 0 or event == "REQUEST_CHANGES":
            return cls(
                False,
                blocking,
                event,
                f"pr-af requested changes with {blocking} blocking finding(s)",
                cost,
                duration,
            )
        if event in ("APPROVE", "COMMENT"):
            return cls(
                True,
                0,
                event,
                "pr-af found nothing it judged blocking",
                cost,
                duration,
            )
        return cls(
            None,
            blocking,
            event,
            "pr-af returned a review without a GitHub event",
            cost,
            duration,
        )
