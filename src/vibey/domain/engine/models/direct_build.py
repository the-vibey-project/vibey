# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A request to build without planning: what `vibey new --build` asks of BUILD."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem


@dataclass(frozen=True, slots=True)
class DirectBuild:
    """Carried on the `build.decompose` job's payload, so no planner is asked."""

    checks: tuple[str, ...] = ()
    """Verification commands the person gave with `--check`."""
    items: tuple[WorkItem, ...] = ()
    """The person's own work plan; empty means the whole task is one item."""
    findings: tuple[str, ...] = ()
    """What REVIEW sent back, added to each item's brief."""

    PAYLOAD_KEY = "direct"

    def to_payload(self) -> dict[str, object]:
        return {
            "checks": list(self.checks),
            "items": [DirectBuild._item_payload(item) for item in self.items],
            "findings": list(self.findings),
        }

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> DirectBuild:
        return cls(
            checks=cls._strings(payload.get("checks")),
            items=tuple(cls._item(raw) for raw in cls._list(payload.get("items"))),
            findings=cls._strings(payload.get("findings")),
        )

    @staticmethod
    def _item_payload(item: WorkItem) -> dict[str, object]:
        return {
            "item_id": item.item_id,
            "title": item.title,
            "acceptance_ids": list(item.acceptance_ids),
            "depends_on": list(item.depends_on),
            "est_effort": item.est_effort.name,
            "files_touched_hint": list(item.files_touched_hint),
            "verification": {
                "commands": list(item.verification.commands),
                "criteria_checked": list(item.verification.criteria_checked),
            },
            "epic": item.epic,
        }

    @staticmethod
    def _item(raw: object) -> WorkItem:
        if not isinstance(raw, Mapping):
            raise ValueError("a direct build's item is not an object")
        verification = raw.get("verification")
        checked = verification if isinstance(verification, Mapping) else {}
        return WorkItem(
            item_id=str(raw["item_id"]),
            title=str(raw["title"]),
            acceptance_ids=DirectBuild._strings(raw.get("acceptance_ids")),
            depends_on=DirectBuild._strings(raw.get("depends_on")),
            est_effort=Effort[str(raw["est_effort"])],
            files_touched_hint=DirectBuild._strings(raw.get("files_touched_hint")),
            verification=VerificationSpec(
                commands=DirectBuild._strings(checked.get("commands")),
                criteria_checked=DirectBuild._strings(checked.get("criteria_checked")),
            ),
            epic=str(raw.get("epic", "")),
        )

    @staticmethod
    def _list(value: object) -> list[object]:
        return list(value) if isinstance(value, (list, tuple)) else []

    @staticmethod
    def _strings(value: object) -> tuple[str, ...]:
        return tuple(str(each) for each in DirectBuild._list(value))
