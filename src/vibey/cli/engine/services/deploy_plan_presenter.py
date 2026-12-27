# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from uuid import UUID

from vibey.cli.engine.services.interfaces.deploy_plan_presenter_interface import (
    DeployPlanPresenterInterface,
)


class DeployPlanPresenter(DeployPlanPresenterInterface):
    """The lines `vibey deploy plan` prints from the newest evaluation a worker recorded.
    Status is evidence-bounded: none recorded is PENDING, no preview is UNKNOWN."""

    def lines(
        self, project_name: str, job_id: UUID, plan: Mapping[str, object] | None
    ) -> list[str]:
        lines = [
            f"Plan Evaluation for {project_name}:",
            f"  • Job:     {job_id} (deploy.plan; a worker evaluates it through its cloud client)",
        ]
        if plan is None:
            lines.append(
                "  • Status:  PENDING — no evaluation is recorded yet; "
                "run 'vibey worker' and ask again"
            )
        elif not plan.get("previewed"):
            lines.append(f"  • Status:  UNKNOWN — {plan.get('reason', '')}")
        else:
            lines.extend(self._evaluated(plan))
        lines.append(
            "  • Budget:  not estimated (vibey has no pricing source; the spec's cost "
            "boundary is not checked against a price)"
        )
        return lines

    def _evaluated(self, plan: Mapping[str, object]) -> list[str]:
        safe = plan.get("is_safe_for_automated_apply") is True
        changes = plan.get("changes")
        actions = [
            change.get("action")
            for change in (changes if isinstance(changes, list) else [])
            if isinstance(change, dict)
        ]
        reasons = plan.get("blocking_reasons")
        destructive = "yes" if plan.get("has_destructive_deletions") is True else "no"
        return [
            f"  • Status:  {'SAFE' if safe else 'BLOCKED'}",
            f"  • Changes: {actions.count('create')} create, {actions.count('modify')} modify, "
            f"{actions.count('delete')} delete, {actions.count('no_change')} unchanged",
            f"  • Destructive Deletions: {destructive}",
            *(
                f"  • Blocking: {reason}"
                for reason in (reasons if isinstance(reasons, list) else [])
            ),
        ]
