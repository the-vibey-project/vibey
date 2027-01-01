# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.completion_mode import CompletionMode
from vibey.domain.engine.models.deployment_decision import DeploymentDecision
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.models.visual_decision import VisualDecision


@dataclass(frozen=True, slots=True)
class TransitionEvidence:
    """Everything a guard needs. Assembled by application/, evaluated here."""

    acceptance_criteria: int = 0
    open_blocking_questions: int = 0
    # DESIGN jobs of this cycle not yet succeeded, failed or cancelled. The design
    # accepted is the finished spec, so research, synthesis and publication must
    # have run first; a spec file alone may be a stale one this cycle never wrote.
    unsettled_design_jobs: int = 0
    unmapped_criteria: tuple[str, ...] = ()
    work_items_total: int = 0
    work_items_settled: int = 0
    integration_green: bool = False
    criteria_with_passing_tests: int = 0
    build_savepoint_exists: bool = False
    open_findings: tuple[FindingRef, ...] = ()
    user_verdict: UserVerdict | None = None
    budget_exhausted: bool = False
    blocked_on_ambiguity: int = 0
    visual_decision: VisualDecision | None = None
    visual_inventory_complete: bool = False
    visual_assets_unresolved: tuple[str, ...] = ()
    visual_direction_rejected: bool = False
    deployment_decision: DeploymentDecision | None = None
    # A person declared the code already exists (`vibey new --review`, ADR-0146).
    existing_code: bool = False
    completion_mode: CompletionMode | None = None
    deployment_spec_accepted: bool = False
    deployment_consent_recorded: bool = False
    deployment_verified: bool = False
    deployment_requires_user_input: bool = False
    deployment_demo_accepted: bool = False
    deployment_attempts: int = 0
    max_deployment_attempts: int = 5
