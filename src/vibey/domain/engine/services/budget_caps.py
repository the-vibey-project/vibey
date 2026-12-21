# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.domain.engine.services.budget_cap_history import BudgetCapHistory
from vibey.domain.engine.services.cap_change_planner import CapChangePlanner
from vibey.domain.engine.services.interfaces.budget_caps_interface import BudgetCapsInterface

type CapValue = float | int | None


class BudgetCaps(BudgetCapsInterface):
    """A project's cycle caps: what a change to them is, and the record of every change.

    The caps live in the project's stored config, `max_cycle_dollars` and
    `max_cycle_turns`, the one place the budget brake reads them
    (`application/budget_source.py::LedgerBudgetSource.caps_from_config`). `vibey budget set`
    and `clear` change them after the project exists. This module is the pure half of that:

    - **A cap is a positive number.** Dollars are a finite number above zero; turns a whole
      number above zero. A bool is refused although `isinstance(True, int)` holds, as the
      brake's parser refuses it. Clearing a cap leaves the project uncapped, exactly as if
      the cap had never been set.
    - **A change is one cap, from old to new.** `CapChange` names the cap, the value it had
      and the value it has now, where `None` is uncapped; each becomes one `BudgetCapChanged`
      event. A request that would leave a cap as it is changes nothing and records nothing,
      so replaying a `set` or a `clear` is a no-op.
    - **Who changed it is a label, not an authority.** `by` is the account that ran the
      command unless the caller names itself (a tool names itself);
      `account` is always the account, so the record says who ran it whatever the label.
    - **The history is the ledger's.** `BudgetCapHistory` reads `BudgetCapChanged` events back
      in the order they were appended, and only those vibey wrote as `trusted`: no engine
      event is mapped onto the kind, but a kind is a string, and an event that did not come
      from the operator's own command is not a change anyone made to the caps.
    """

    """A cap's value: dollars are a float, turns an int, and `None` is no cap."""

    @classmethod
    @functools.cache
    def cap_change_planner(cls) -> CapChangePlanner:
        return CapChangePlanner()

    """The planner every change to a cap shares. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def budget_cap_history(cls) -> BudgetCapHistory:
        return BudgetCapHistory()

    """The projection every reader of a project's cap history shares. Stateless."""
