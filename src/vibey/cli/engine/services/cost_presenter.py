# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Sequence

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.cli.engine.services.budget_support import BudgetSupport
from vibey.cli.engine.services.interfaces.cost_presenter_interface import CostPresenterInterface


class CostPresenter(CostPresenterInterface):
    """Renders spend against caps."""

    def lines(self, budget: ProjectBudget, records: Sequence[EngineHealthRecord]) -> list[str]:
        ledger = budget.budget
        dollar_cap = (
            f"${ledger.max_dollars:.2f}" if ledger.max_dollars is not None else "none (uncapped)"
        )
        turn_cap = str(ledger.max_turns) if ledger.max_turns is not None else "none"
        lines = [
            f"Project: {budget.name} (Cycle {budget.cycle})",
            f"Cycle spend:      ${ledger.dollars_spent:.2f} ({ledger.turns_spent} turns)",
            f"Cycle dollar cap: {dollar_cap}",
            f"Cycle turn cap:   {turn_cap}",
        ]
        if ledger.any_exhausted:
            lines.append("Cap reached: the next BUILD session parks a budget_exhausted gate.")
        lines += ["", "Per-engine (BUILD sessions, all cycles):"]
        lines += [
            f"  • {r.engine_id}: ${r.cost_usd_cycle:.2f} ({r.selected_count} selections)"
            for r in records
        ]
        # Only BUILD sessions are recorded with a cost: say so rather than imply zero.
        lines.append("DESIGN and DECOMPOSE sessions: spend is not recorded, so not counted here.")
        return lines

    def cost_json(self, budget: ProjectBudget, records: Sequence[EngineHealthRecord]) -> str:
        document = BudgetSupport.budget_presenter().document(budget)
        del document["history"]
        document["engines"] = [
            {
                "engine_id": r.engine_id.value,
                "cost_usd_all_cycles": r.cost_usd_cycle,
                "selected_count": r.selected_count,
            }
            for r in records
        ]
        return json.dumps(document, indent=2)
