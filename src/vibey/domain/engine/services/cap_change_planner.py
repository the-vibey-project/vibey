# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import math
from collections.abc import Iterable
from typing import ClassVar

from vibey.domain.engine.contracts.cap_request import CapRequest
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.invalid_budget_change import InvalidBudgetChange
from vibey.domain.engine.services.actor_label_policy import ActorLabelPolicy
from vibey.domain.engine.services.cap_change import CapChange
from vibey.domain.engine.services.interfaces.cap_change_planner_interface import (
    CapChangePlannerInterface,
)
from vibey.domain.engine.services.interfaces.cycle_caps_interface import CycleCapsInterface

type CapValue = float | int | None


class CapChangePlanner(CapChangePlannerInterface):
    """Refuses what is not a cap, and says what a request changes. Pure."""

    MAX_ACTOR_LENGTH: ClassVar[int] = ActorLabelPolicy.MAX_LENGTH
    """Long enough for any account or tool name; short enough for one line of output."""

    _actors: ClassVar[ActorLabelPolicy] = ActorLabelPolicy(
        subject="the name a change is recorded under", error=InvalidBudgetChange
    )

    def setting(self, *, max_dollars: object = None, max_turns: object = None) -> CapRequest:
        """A request to set the dollar cap, the turn cap, or both. Raises
        `InvalidBudgetChange` for a value that is not a cap, or when neither is given."""
        if max_dollars is None and max_turns is None:
            raise InvalidBudgetChange("nothing to set: name a dollar cap, a turn cap, or both")
        values: dict[CapField, float | int] = {}
        if max_dollars is not None:
            values[CapField.MAX_CYCLE_DOLLARS] = self.dollars(max_dollars)
        if max_turns is not None:
            values[CapField.MAX_CYCLE_TURNS] = self.turns(max_turns)
        return CapRequest(set_to=values)

    def clearing(self, caps: Iterable[CapField]) -> CapRequest:
        """A request to remove caps, leaving the project uncapped for each. Raises
        `InvalidBudgetChange` when it names none."""
        cleared = frozenset(caps)
        if not cleared:
            raise InvalidBudgetChange(
                "nothing to clear: name the dollar cap, the turn cap, or both"
            )
        return CapRequest(set_to={}, clear=cleared)

    def plan(self, current: CycleCapsInterface, request: CapRequest) -> tuple[CapChange, ...]:
        """The changes `request` makes to `current`, dollars first. A cap the request
        would leave as it is -- set to the value it has, or cleared when already
        uncapped -- is not a change."""
        changes: list[CapChange] = []
        for cap in CapField:
            if cap in request.set_to:
                new: CapValue = request.set_to[cap]
            elif cap in request.clear:
                new = None
            else:
                continue
            old = current.value_of(cap)
            if new != old:
                changes.append(CapChange(field=cap, old=old, new=new))
        return tuple(changes)

    def actor(self, label: str | None, *, account: str) -> str:
        """Who a change is recorded as: `label` when the caller names itself, else the
        account. Checked by the family's one actor-label policy
        (`domain/actor_label.py`), refusing in the budget's own words."""
        return self._actors.resolve(label, account=account)

    @staticmethod
    def dollars(value: object) -> float:
        """A dollar cap: a finite number above zero. Infinity and NaN are refused as
        well as zero and below: none is a cap, and the config's JSON cannot hold them."""
        amount = math.nan
        if isinstance(value, int | float) and not isinstance(value, bool):
            try:
                amount = float(value)
            except OverflowError:  # an int too large for a float is no amount either
                amount = math.nan
        if not math.isfinite(amount) or amount <= 0:
            raise InvalidBudgetChange(
                f"a dollar cap must be a number above zero, not {value!r}; "
                "clear the cap to remove it"
            )
        return amount

    @staticmethod
    def turns(value: object) -> int:
        """A turn cap: a whole number above zero."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise InvalidBudgetChange(
                f"a turn cap must be a whole number above zero, not {value!r}; "
                "clear the cap to remove it"
            )
        return value
