# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface


@dataclass(frozen=True, slots=True)
class BudgetChange:
    """What `vibey budget set` or `clear` did, and what holds now.

    `by` is the name the change was recorded under. `parked` holds the project's open
    `budget_exhausted` gates: a changed cap applies to a job parked on one only once the
    gate is answered, so the command says so rather than leaving a person waiting.
    """

    after: ProjectBudget
    by: str
    changes: tuple[CapChangeInterface, ...] = ()
    parked: tuple[HumanGateRecord, ...] = ()
