# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one deployment plan evaluation found, and how it reads (#507)."""

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.deployment_plan_report_interface import (
    DeploymentPlanReportInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
from vibey.domain.engine.models.plan_evaluation import PlanEvaluation


@dataclass(frozen=True, slots=True)
class DeploymentPlanReport(DeploymentPlanReportInterface):
    """A client that cannot preview yields "unknown", never "safe" (sub-doctrine 10.f), and no
    price source exists, so the record says the cost was not estimated."""

    spec_id: str
    scope_digest: str
    provider: str
    existing_resources: int
    previewed: bool
    evaluation: PlanEvaluation | None
    reason: str

    @property
    def safe_for_apply(self) -> bool:
        return (
            self.previewed
            and self.evaluation is not None
            and self.evaluation.is_safe_for_automated_apply
        )

    def blocking_class(self) -> DeploymentFailureClass | None:
        if self.safe_for_apply:
            return None
        if not self.previewed or self.evaluation is None:
            return DeploymentFailureClass.AMBIGUOUS_CONFIGURATION
        if self.evaluation.has_destructive_deletions:
            return DeploymentFailureClass.DESTRUCTIVE_DATA_MIGRATION
        return DeploymentFailureClass.CAP_EXHAUSTED

    def summary(self) -> str:
        if not self.previewed or self.evaluation is None:
            return f"plan unknown: {self.reason}"
        actions = [change.action for change in self.evaluation.changes]
        counts = ", ".join(
            f"{actions.count(action)} {word}"
            for action, word in (
                (ChangeAction.CREATE, "create"),
                (ChangeAction.MODIFY, "modify"),
                (ChangeAction.DELETE, "delete"),
                (ChangeAction.NO_CHANGE, "unchanged"),
            )
        )
        text = f"plan: {len(actions)} change(s) — {counts}; cost not estimated"
        if self.evaluation.blocking_reasons:
            text += f"; blocked: {'; '.join(self.evaluation.blocking_reasons)}"
        return text

    def to_payload(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "decision": "deployment_plan_evaluated"
            if self.previewed
            else "deployment_plan_unknown",
            "spec_id": self.spec_id,
            "scope_digest": self.scope_digest,
            "provider": self.provider,
            "existing_resources": self.existing_resources,
            "previewed": self.previewed,
            "reason": self.reason,
            "cost_estimated": False,
        }
        if self.previewed and self.evaluation is not None:
            payload["changes"] = [
                {
                    "resource_id": change.resource_id,
                    "resource_type": change.resource_type,
                    "action": change.action.value,
                }
                for change in self.evaluation.changes
            ]
            payload["has_destructive_deletions"] = self.evaluation.has_destructive_deletions
            payload["exceeds_budget"] = self.evaluation.exceeds_budget
            payload["is_safe_for_automated_apply"] = self.evaluation.is_safe_for_automated_apply
            payload["blocking_reasons"] = list(self.evaluation.blocking_reasons)
        return payload
