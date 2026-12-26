# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey status --json`'s document, in one place for both readers of it.

`vibey status --json` prints it and the hub's status route returns it (ADR-0067), so the
two can never disagree about what a project's status is: a client reads the same keys
whichever way it asks (doctrine 7).
"""

from __future__ import annotations

import functools

from vibey.cli.engine.services.engines import Engines
from vibey.cli.engine.services.interfaces.status_presenter_interface import StatusPresenterInterface
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.tui.engine.models.dashboard_state import DashboardState


class StatusPresenter(StatusPresenterInterface):
    """Renders one project's dashboard state as the status document."""

    def document(self, state: DashboardState) -> dict[str, object]:
        return {
            "project_id": str(state.project_id),
            "name": state.project_name,
            "phase": state.phase.value,
            "cycle": state.cycle,
            "max_cycles": state.max_cycles,
            "repo_path": str(state.repo_path),
            "visual_decision": state.visual_decision,
            "deployment_decision": state.deployment_decision,
            "queue_depth": {k.value: v for k, v in state.queue_depth.items()},
            "circuits": [Engines.engines_presenter().document(c) for c in state.circuits],
            "active_worktrees": list(state.active_worktrees),
            # What the above stands on: object, source, scope and cutoff (10.f, ADR-0040).
            "evidence": [claim.to_payload() for claim in state.evidence],
            # Named by the domain, not rebuilt by each reader: the delivery bridge
            # publishes exactly this branch, and a second copy of the naming rule is how
            # a reader ends up pushing some other project's `vibey/<cycle>/integration`.
            "integration_branch": WorktreeNaming(state.project_id, state.cycle).integration_branch,
        }

    @classmethod
    @functools.cache
    def status_presenter(cls) -> StatusPresenter:
        return StatusPresenter()

    """The one status document. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
