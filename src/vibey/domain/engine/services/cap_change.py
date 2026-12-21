# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface

type CapValue = float | int | None


@dataclass(frozen=True, slots=True)
class CapChange(CapChangeInterface):
    """One cap, from the value it had to the value it has now. `None` is uncapped."""

    field: CapField
    old: CapValue
    new: CapValue

    def payload(self, *, by: str, account: str) -> dict[str, object]:
        """The `BudgetCapChanged` event's payload: what changed, the name the change was
        made under, and the account that made it."""
        return {
            "field": self.field.value,
            "old": self.old,
            "new": self.new,
            "by": by,
            "account": account,
        }
