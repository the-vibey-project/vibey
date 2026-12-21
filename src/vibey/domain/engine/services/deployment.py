# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.deployment_attempt_record import DeploymentAttemptRecord
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
from vibey.domain.engine.models.deployment_ladder_decision import DeploymentLadderDecision
from vibey.domain.engine.models.deployment_route import DeploymentRoute
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.models.plan_evaluation import PlanEvaluation
from vibey.domain.engine.models.recovery_action import RecoveryAction
from vibey.domain.engine.models.recovery_action_type import RecoveryActionType
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.models.verification_dimension import VerificationDimension
from vibey.domain.engine.models.verification_result import VerificationResult
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.interfaces.deployment_interface import DeploymentInterface


class Deployment(DeploymentInterface):
    """Immutable DeploymentSpec, consent verification, and failure routing policy.

    Milestone 10 task 10.2.
    """

    TargetScope = AzureTargetScope

    CloudTargetScope = TargetScope

    @staticmethod
    def classify_deployment_failure(failure_class: DeploymentFailureClass) -> DeploymentRoute:
        """Classifies deployment failures into deterministic routing decisions according to ADR-0013."""
        match failure_class:
            case (
                DeploymentFailureClass.TRANSIENT_CAPACITY
                | DeploymentFailureClass.IDEMPOTENT_CONFLICT
            ):
                return DeploymentRoute.STAY_IN_EXECUTE
            case DeploymentFailureClass.APPLICATION_DEFECT:
                return DeploymentRoute.ROUTE_TO_DESIGN
            case _:
                return DeploymentRoute.ENTER_REVIEW

    @staticmethod
    def evaluate_iac_plan(
        changes: Sequence[NormalizedResourceChange], cost_boundary: CostBoundary
    ) -> PlanEvaluation:
        """Evaluates an IaC changeset against safety invariants and cost boundaries."""
        total_cost = sum(c.estimated_monthly_cost_usd for c in changes)
        destructive = any(c.action == ChangeAction.DELETE for c in changes)
        over_budget = total_cost > cost_boundary.max_monthly_budget_usd

        reasons: list[str] = []
        if destructive:
            reasons.append("Plan includes destructive resource deletions.")
        if over_budget:
            reasons.append(
                f"Estimated monthly cost (${total_cost:.2f}) exceeds monthly budget "
                f"(${cost_boundary.max_monthly_budget_usd:.2f})."
            )

        safe = (not destructive) and (not over_budget)

        return PlanEvaluation(
            changes=tuple(changes),
            total_estimated_monthly_cost_usd=total_cost,
            has_destructive_deletions=destructive,
            exceeds_budget=over_budget,
            is_safe_for_automated_apply=safe,
            blocking_reasons=tuple(reasons),
        )

    @staticmethod
    def evaluate_retry_ladder(
        attempt: DeploymentAttemptRecord, spec: DeploymentSpec
    ) -> tuple[DeploymentLadderDecision, str]:
        """Evaluates retry and escalation ladder against attempt limits and dollar caps."""
        if attempt.total_spent_usd > spec.cost_boundary.max_deployment_cost_usd:
            return (
                DeploymentLadderDecision.HALT_AND_TRIAGE,
                f"Deployment dollar cap exceeded (${attempt.total_spent_usd:.2f} > "
                f"${spec.cost_boundary.max_deployment_cost_usd:.2f})",
            )

        if attempt.elapsed_seconds > 1800.0:
            return (
                DeploymentLadderDecision.HALT_AND_TRIAGE,
                f"Deployment timeout elapsed cap exceeded ({attempt.elapsed_seconds:.1f}s > 1800.0s)",
            )

        max_allowed_attempts = spec.recovery_policy.max_rollback_attempts + 1
        if attempt.attempt_number >= max_allowed_attempts:
            return (
                DeploymentLadderDecision.HALT_AND_TRIAGE,
                f"Max deployment attempts exceeded "
                f"({attempt.attempt_number} >= {max_allowed_attempts})",
            )

        if attempt.last_failure_class in (
            DeploymentFailureClass.TRANSIENT_CAPACITY,
            DeploymentFailureClass.IDEMPOTENT_CONFLICT,
        ):
            return (
                DeploymentLadderDecision.RETRY,
                f"Transient failure ({attempt.last_failure_class}) eligible for retry with backoff",
            )

        if spec.recovery_policy.auto_rollback_on_health_failure:
            return (
                DeploymentLadderDecision.ROLLBACK,
                "Health failure encountered; initiating automated rollback",
            )

        return (
            DeploymentLadderDecision.HALT_AND_TRIAGE,
            "Non-retryable failure requires human triage in review",
        )

    @staticmethod
    def evaluate_exposure_step(
        current_percent: int,
        *,
        is_healthy: bool,
        policy: RecoveryPolicy,
        step_size: int = 25,
    ) -> tuple[int, RecoveryAction | None]:
        """Computes next traffic percentage or required policy-bound recovery action."""
        if not is_healthy:
            if policy.auto_rollback_on_health_failure:
                return (
                    0,
                    RecoveryAction(
                        action_type=RecoveryActionType.ROLLBACK,
                        target_revision_or_slot="previous_stable",
                        initiated_reason="Health check degradation during rollout",
                    ),
                )
            return (
                current_percent,
                RecoveryAction(
                    action_type=RecoveryActionType.FALLBACK,
                    target_revision_or_slot="hold",
                    initiated_reason="Health check degradation with auto-rollback disabled",
                ),
            )

        next_percent = min(100, current_percent + step_size)
        return (next_percent, None)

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
        dimension_results = {
            "convergence": convergence_succeeded,
            "health": 200 <= health_status_code < 300,
            "smoke": smoke_commands_passed,
            "bake_window": bake_window_errors_count == 0,
        }

        if not convergence_succeeded:
            return VerificationResult(
                passed=False,
                dimension_results=dimension_results,
                failed_dimension=VerificationDimension.CONVERGENCE,
                failure_reason="Convergence failed: resource provisioning state is not Succeeded",
            )

        if not (200 <= health_status_code < 300):
            return VerificationResult(
                passed=False,
                dimension_results=dimension_results,
                failed_dimension=VerificationDimension.HEALTH,
                failure_reason=(
                    f"Health check at {contract.health_endpoint} failed with HTTP status "
                    f"{health_status_code}"
                ),
            )

        if not smoke_commands_passed:
            return VerificationResult(
                passed=False,
                dimension_results=dimension_results,
                failed_dimension=VerificationDimension.SMOKE,
                failure_reason="One or more smoke/acceptance verification commands failed",
            )

        if bake_window_errors_count > 0:
            return VerificationResult(
                passed=False,
                dimension_results=dimension_results,
                failed_dimension=VerificationDimension.BAKE_WINDOW,
                failure_reason=(
                    f"Bake window ({contract.bake_window_seconds}s) recorded "
                    f"{bake_window_errors_count} error occurrences"
                ),
            )

        return VerificationResult(
            passed=True,
            dimension_results=dimension_results,
            failed_dimension=None,
            failure_reason=None,
        )
