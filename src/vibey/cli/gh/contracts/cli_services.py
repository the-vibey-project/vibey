# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The service classes the command line dispatches to, as a declared seam (#480, #481)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
    LaneReadinessInterface,
)
from vibey.infrastructure.gh.services.issue_automation import IssueAutomation
from vibey.infrastructure.gh.services.issue_triage import IssueTriage
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.sovereign import Sovereign
from vibey.infrastructure.gh.services.superseded_report import SupersededReport
from vibey.infrastructure.gh.services.verdict import Verdict


@dataclass(frozen=True, kw_only=True)
class CliServices:
    """A field per service, defaulting to production. A test hands `Cli.main` its own."""

    merge_train: type[Verdict] = Verdict
    pr_automation: type[PrAutomation] = PrAutomation
    issue_automation: type[IssueAutomation] = IssueAutomation
    superseded_report: type[SupersededReport] = SupersededReport
    fit_support: type[FitSupport] = FitSupport
    local_review: type[LocalReview] = LocalReview
    issue_triage: type[IssueTriage] = IssueTriage
    sovereign: type[Sovereign] = Sovereign
    # None is the command line's own reading of the declared runner and model.
    lane_readiness: Callable[[GhConfig], LaneReadinessInterface] | None = None
