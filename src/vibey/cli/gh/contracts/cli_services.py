# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The service classes the command line dispatches to, as a declared seam (#480, #481)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TextIO

from vibey.cli.gh.services.surfaces import Surfaces
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.advisory_gate import AdvisoryGate
from vibey.infrastructure.gh.services.approval_check import ApprovalCheck
from vibey.infrastructure.gh.services.branch_health import BranchHealth
from vibey.infrastructure.gh.services.ci_nightly import CiNightly
from vibey.infrastructure.gh.services.contributor_setup import ContributorSetup
from vibey.infrastructure.gh.services.conversation import Conversation
from vibey.infrastructure.gh.services.diff import Diff
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.heartbeat_timer import HeartbeatTimer
from vibey.infrastructure.gh.services.interfaces.contributor_setup_interface import (
    ContributorSetupInterface,
)
from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
    LaneReadinessInterface,
)
from vibey.infrastructure.gh.services.interfaces.profile_drift_interface import (
    ProfileDriftInterface,
)
from vibey.infrastructure.gh.services.interfaces.sabbath_guard_interface import (
    SabbathGuardInterface,
)
from vibey.infrastructure.gh.services.issue_automation import IssueAutomation
from vibey.infrastructure.gh.services.issue_triage import IssueTriage
from vibey.infrastructure.gh.services.json_forge_inventory import JsonForgeInventory
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.operation_estimator import OperationEstimator
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.profile_drift import ProfileDrift
from vibey.infrastructure.gh.services.promote import Promote
from vibey.infrastructure.gh.services.realign import Realign
from vibey.infrastructure.gh.services.reconcile import Reconcile
from vibey.infrastructure.gh.services.release_result import ReleaseResult
from vibey.infrastructure.gh.services.review_outcome_reader import ReviewOutcomeReader
from vibey.infrastructure.gh.services.revision_reader import RevisionReader
from vibey.infrastructure.gh.services.ruleset_drift import RulesetDrift
from vibey.infrastructure.gh.services.sabbath_guard import SabbathGuard
from vibey.infrastructure.gh.services.skip_marker_guard import SkipMarkerGuard
from vibey.infrastructure.gh.services.slot_commands import SlotCommands
from vibey.infrastructure.gh.services.sovereign import Sovereign
from vibey.infrastructure.gh.services.superseded_report import SupersededReport
from vibey.infrastructure.gh.services.tidy_report import TidyReport
from vibey.infrastructure.gh.services.tracking_issue import TrackingIssue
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
    # None is this host's own guard, built from the configuration.
    sabbath_guard: Callable[[GhConfig], SabbathGuardInterface] | None = None
    # Re-fires the workflows a Sabbath window held.
    resume_dispatch: Callable[..., list[str]] = SabbathGuard.resume_dispatch
    # None is the command line's own reading of the declared runner and model.
    lane_readiness: Callable[[GhConfig], LaneReadinessInterface] | None = None
    advisory_gate: type[AdvisoryGate] = AdvisoryGate
    approval_check: type[ApprovalCheck] = ApprovalCheck
    branch_health: type[BranchHealth] = BranchHealth
    ci_nightly: type[CiNightly] = CiNightly
    contributor_setup: Callable[[GhConfig], ContributorSetupInterface] = ContributorSetup
    forge_inventory: type[JsonForgeInventory] = JsonForgeInventory
    profile_drift: Callable[[], ProfileDriftInterface] = ProfileDrift
    review_outcome_reader: type[ReviewOutcomeReader] = ReviewOutcomeReader
    revision_reader: type[RevisionReader] = RevisionReader
    ruleset_drift: type[RulesetDrift] = RulesetDrift
    skip_marker_guard: type[SkipMarkerGuard] = SkipMarkerGuard
    slot_commands: type[SlotCommands] = SlotCommands
    tracking_issue: type[TrackingIssue] = TrackingIssue
    action: type[Action] = Action
    forge_selector: type[ForgeSelector] = ForgeSelector
    heartbeat_timer: type[HeartbeatTimer] = HeartbeatTimer
    operation_estimator: type[OperationEstimator] = OperationEstimator
