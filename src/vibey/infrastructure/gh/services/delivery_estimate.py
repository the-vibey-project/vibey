# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
    BillingUsageInterface,
)
from vibey.infrastructure.gh.services.interfaces.work_history_interface import WorkHistoryInterface

if TYPE_CHECKING:
    pass
    from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.interfaces.delivery_estimate_interface import (
    DeliveryEstimateInterface,
)
from vibey.infrastructure.gh.services.work_history import WorkHistory


class DeliveryEstimate(DeliveryEstimateInterface):
    """The continuous delivery forecast: time, cost and the material state.

    This module is the executable form of the paper's calculus.  It keeps three
    things separate so a useful number can never masquerade as a measurement:

    * work history is calculated from issues, pull requests and commits;
    * the billing snapshot is read from the conductor ledger, using the same
      dollars/turns vocabulary as the budget brake; and
    * the forecast applies the configurable ``phi`` dilation to the 18-coordinate
      material state and records every assumption beside the result.

    The calculator is pure.  GitHub, the local git history and JSONL ledgers are
    read by the adapters in ``delivery_sources`` and ``estimate_ledger``.  That
    split makes a forecast reproducible in a test or from an archived snapshot.
    """

    DEFAULT_SIZE_WEIGHTS: Final[tuple[tuple[str, float], ...]] = (
        ("xs", 0.5),
        ("s", 1.0),
        ("m", 3.0),
        ("l", 6.0),
        ("xl", 12.0),
    )

    BILLING_USAGE_FIELDS: Final[tuple[str, ...]] = (
        "elapsed_seconds",
        "dollars",
        "turn_completed_events",
        "budget_turns",
        "ledger_events",
        "phase_transition_events",
        "capacity_rejections",
        "handoffs",
        "tool_invocations",
        "file_edits",
        "artifacts_produced",
        "generation_seconds",
    )

    @staticmethod
    def _number(value: object) -> float | None:
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
        ):
            return None
        return float(value)

    @staticmethod
    def _rounded(value: float | None) -> float | None:
        return None if value is None else round(value, 8)

    @staticmethod
    def _as_history(history: WorkHistoryInterface) -> WorkHistory:
        return (
            history
            if isinstance(history, WorkHistory)
            else WorkHistory(
                **{
                    field: getattr(history, field)
                    for field in (
                        "issue_count",
                        "open_issue_count",
                        "open_pull_request_count",
                        "merged_pull_request_count",
                        "commit_count",
                        "open_issue_units",
                        "open_pull_request_units",
                        "remaining_units",
                        "completed_units",
                        "active_commit_days",
                        "active_merge_days",
                        "mean_units_per_merge_day",
                        "median_units_per_merge_day",
                        "mean_commits_per_active_day",
                        "median_commits_per_active_day",
                    )
                }
            )
        )

    @staticmethod
    def _as_usage(usage: BillingUsageInterface) -> BillingUsage:
        from vibey.infrastructure.gh.services.billing_usage import BillingUsage

        return (
            usage
            if isinstance(usage, BillingUsage)
            else DeliveryEstimate._usage_from_values(
                {field: getattr(usage, field) for field in DeliveryEstimate.BILLING_USAGE_FIELDS}
            )
        )

    @staticmethod
    def _usage_from_values(values: Mapping[str, object]) -> BillingUsage:
        from vibey.infrastructure.gh.services.billing_usage import BillingUsage

        return BillingUsage(
            elapsed_seconds=DeliveryEstimate._optional_float(values.get("elapsed_seconds")),
            dollars=DeliveryEstimate._optional_float(values.get("dollars")),
            turn_completed_events=DeliveryEstimate._optional_int(
                values.get("turn_completed_events")
            ),
            budget_turns=DeliveryEstimate._optional_int(values.get("budget_turns")),
            ledger_events=DeliveryEstimate._optional_int(values.get("ledger_events")),
            phase_transition_events=DeliveryEstimate._optional_int(
                values.get("phase_transition_events")
            ),
            capacity_rejections=DeliveryEstimate._optional_int(values.get("capacity_rejections")),
            handoffs=DeliveryEstimate._optional_int(values.get("handoffs")),
            tool_invocations=DeliveryEstimate._optional_int(values.get("tool_invocations")),
            file_edits=DeliveryEstimate._optional_int(values.get("file_edits")),
            artifacts_produced=DeliveryEstimate._optional_int(values.get("artifacts_produced")),
            generation_seconds=DeliveryEstimate._optional_float(values.get("generation_seconds")),
        )

    @staticmethod
    def _optional_float(value: object) -> float | None:
        return (
            float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None
        )

    @staticmethod
    def _optional_int(value: object) -> int | None:
        return int(value) if isinstance(value, int) and not isinstance(value, bool) else None
