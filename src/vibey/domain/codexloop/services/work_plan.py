# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.plan_item import PlanItem
from vibey.domain.codexloop.models.plan_support import PlanSupport
from vibey.domain.codexloop.services.interfaces.work_plan_interface import WorkPlanInterface


@dataclass(frozen=True, slots=True)
class WorkPlan(WorkPlanInterface):
    items: tuple[PlanItem, ...]

    @classmethod
    def parse(cls, text: str) -> WorkPlan:
        items: list[PlanItem] = []
        for line in text.splitlines():
            matched = PlanSupport._CHECKBOX.match(line.rstrip())
            if matched is None:
                continue
            marker, name = matched.group(1), matched.group(2).strip()
            items.append(PlanItem(name=name, done=marker in "xX"))
        if not items:
            raise ConfigurationError("work plan has no checkbox items")
        return cls(items=tuple(items))

    @property
    def remaining_work(self) -> tuple[str, ...]:
        return tuple(item.name for item in self.items if not item.done)
