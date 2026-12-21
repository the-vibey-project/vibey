# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Deployment` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cost_boundary import CostBoundary
    from vibey.domain.engine.models.deployment_attempt_record import DeploymentAttemptRecord
    from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
    from vibey.domain.engine.models.deployment_ladder_decision import DeploymentLadderDecision
    from vibey.domain.engine.models.deployment_route import DeploymentRoute
    from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
    from vibey.domain.engine.models.plan_evaluation import PlanEvaluation
    from vibey.domain.engine.models.recovery_action import RecoveryAction
    from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
    from vibey.domain.engine.models.verification_contract import VerificationContract
    from vibey.domain.engine.models.verification_result import VerificationResult
    from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
        DeploymentSpecInterface,
    )


@runtime_checkable
class DeploymentInterface(Protocol):
    @staticmethod
    def classify_deployment_failure(failure_class: DeploymentFailureClass) -> DeploymentRoute:
        """Classifies deployment failures into deterministic routing decisions according to ADR-0013."""
        ...

    @staticmethod
    def evaluate_iac_plan(
        changes: Sequence[NormalizedResourceChange], cost_boundary: CostBoundary
    ) -> PlanEvaluation:
        """Evaluates an IaC changeset against safety invariants and cost boundaries."""
        ...

    @staticmethod
    def evaluate_retry_ladder(
        attempt: DeploymentAttemptRecord, spec: DeploymentSpecInterface
    ) -> tuple[DeploymentLadderDecision, str]:
        """Evaluates retry and escalation ladder against attempt limits and dollar caps."""
        ...

    @staticmethod
    def evaluate_exposure_step(
        current_percent: int, *, is_healthy: bool, policy: RecoveryPolicy, step_size: int = ...
    ) -> tuple[int, RecoveryAction | None]:
        """Computes next traffic percentage or required policy-bound recovery action."""
        ...

    @staticmethod
    def evaluate_verification_contract(
        contract: VerificationContract,
        *,
        convergence_succeeded: bool,
        health_status_code: int,
        smoke_commands_passed: bool,
        bake_window_errors_count: int,
    ) -> VerificationResult:
        """Evaluates all 4 dimensions of the deployment runtime verification contract."""
        ...
