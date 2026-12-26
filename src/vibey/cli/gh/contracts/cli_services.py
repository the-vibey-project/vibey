# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The service classes the command line dispatches to, as a declared seam (#480, #481)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TextIO

from vibey.cli.gh.services.surfaces import Surfaces
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.conversation import Conversation
from vibey.infrastructure.gh.services.diff import Diff
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
    LaneReadinessInterface,
)
from vibey.infrastructure.gh.services.issue_automation import IssueAutomation
from vibey.infrastructure.gh.services.issue_triage import IssueTriage
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.promote import Promote
from vibey.infrastructure.gh.services.realign import Realign
from vibey.infrastructure.gh.services.reconcile import Reconcile
from vibey.infrastructure.gh.services.release_result import ReleaseResult
from vibey.infrastructure.gh.services.sovereign import Sovereign
from vibey.infrastructure.gh.services.superseded_report import SupersededReport
from vibey.infrastructure.gh.services.tidy_report import TidyReport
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
    reconcile: type[Reconcile] = Reconcile
    realign: type[Realign] = Realign
    promote: type[Promote] = Promote
    conversation: type[Conversation] = Conversation
    diff: type[Diff] = Diff
    tidy_report: type[TidyReport] = TidyReport
    surfaces: type[Surfaces] = Surfaces
    release_result: type[ReleaseResult] = ReleaseResult
    # None reads the process's own standard input.
    stdin: TextIO | None = None
    # None is the command line's own reading of the declared runner and model.
    lane_readiness: Callable[[GhConfig], LaneReadinessInterface] | None = None
