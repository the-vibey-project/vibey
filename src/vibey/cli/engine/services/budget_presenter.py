# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Sequence
from datetime import UTC

from vibey.application.engine.contracts.budget_change import BudgetChange
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.cli.engine.services.budget_support import BudgetSupport
from vibey.cli.engine.services.interfaces.budget_presenter_interface import BudgetPresenterInterface
from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
    GateAnswerCommandsInterface,
)
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.cap_history_entry import (
    CapHistoryEntry,
)


class BudgetPresenter(BudgetPresenterInterface):
    """Renders budgets for a person as short plain blocks, or as the JSON contract."""

    def __init__(
        self, answers: GateAnswerCommandsInterface = BudgetSupport.RESUME_UNDER_THE_STORED_CAPS
    ) -> None:
        self._answers = answers

    def budget(self, budget: ProjectBudget) -> list[str]:
        ledger = budget.budget
        dollar_cap = (
            f"cap {self._money(ledger.max_dollars)}" if ledger.max_dollars is not None else "no cap"
        )
        turn_cap = f"cap {ledger.max_turns}" if ledger.max_turns is not None else "no cap"
        lines = [
            f"{budget.name} ({budget.project_id}), cycle {budget.cycle}",
            f"  dollars: ${ledger.dollars_spent:.2f} spent this cycle; {dollar_cap}",
            f"  turns:   {ledger.turns_spent} spent this cycle; {turn_cap}",
        ]
        reached = [
            name
            for name, hit in (
                ("dollar cap", ledger.dollars_exhausted),
                ("turn cap", ledger.turns_exhausted),
            )
            if hit
        ]
        if reached:
            verb = "is" if len(reached) == 1 else "are"
            lines.append(
                f"  The {' and the '.join(reached)} {verb} reached: the next BUILD session "
                "will park a budget_exhausted gate."
            )
        if budget.history:
            last = budget.history[-1]
            count = len(budget.history)
            lines.append(
                f"  last change: {self._entry(last)}"
                f" ({count} change{'' if count == 1 else 's'} in all)"
            )
        else:
            lines.append("  last change: none since the project was created")
        return lines

    def budgets(self, budgets: Sequence[ProjectBudget]) -> list[str]:
        if not budgets:
            return ["no projects yet; create one with `vibey new <name> --repo <path>`"]
        lines: list[str] = []
        for budget in budgets:
            if lines:
                lines.append("")
            lines.extend(self.budget(budget))
        return lines

    def document(self, budget: ProjectBudget) -> dict[str, object]:
        ledger = budget.budget
        return {
            "project_id": str(budget.project_id),
            "name": budget.name,
            "cycle": budget.cycle,
            "caps": {
                CapField.MAX_CYCLE_DOLLARS.value: ledger.max_dollars,
                CapField.MAX_CYCLE_TURNS.value: ledger.max_turns,
            },
            "spend": {"dollars": ledger.dollars_spent, "turns": ledger.turns_spent},
            "exhausted": budget.exhausted,
            "history": [
                {
                    "at": entry.at.isoformat(),
                    "by": entry.by,
                    "field": entry.field,
                    "old": entry.old,
                    "new": entry.new,
                }
                for entry in budget.history
            ],
        }

    def budget_json(self, budget: ProjectBudget) -> str:
        return json.dumps(self.document(budget), indent=2)

    def budgets_json(self, budgets: Sequence[ProjectBudget]) -> str:
        return json.dumps([self.document(budget) for budget in budgets], indent=2)

    def change(self, change: BudgetChange) -> list[str]:
        if change.changes:
            lines = [f"Changed by {change.by}:"]
            lines.extend(
                f"  {BudgetSupport._CAP_NAMES[item.field.value]}: {self._value(item.field.value, item.old)} -> "
                f"{self._value(item.field.value, item.new)}"
                for item in change.changes
            )
        else:
            lines = ["Nothing changed: the caps were already as asked."]
        lines.append("")
        lines.extend(self.budget(change.after))
        if change.parked:
            count = len(change.parked)
            jobs = "1 job is" if count == 1 else f"{count} jobs are"
            lines.append("")
            lines.append(
                f"{jobs} still parked on a budget_exhausted gate. A changed cap applies once "
                f"the gate is answered:"
            )
            lines.extend(f"  {self._answers.command(gate)}" for gate in change.parked)
        return lines

    def _entry(self, entry: CapHistoryEntry) -> str:
        name = BudgetSupport._CAP_NAMES.get(entry.field, entry.field)
        old = self._value(entry.field, entry.old)
        new = self._value(entry.field, entry.new)
        at = entry.at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        who = f"by {entry.by}, " if entry.by else ""
        return f"{name} {old} -> {new}, {who}{at}"

    def _value(self, field: str, value: object) -> str:
        if value is None:
            return "none"
        if (
            field == CapField.MAX_CYCLE_DOLLARS.value
            and isinstance(value, int | float)
            and not isinstance(value, bool)
        ):
            return self._money(float(value))
        return str(value)

    @staticmethod
    def _money(amount: float) -> str:
        """Cents, unless the cap was set finer than that: a cap is shown as set."""
        return f"${amount:.2f}" if round(amount, 2) == amount else f"${amount}"
