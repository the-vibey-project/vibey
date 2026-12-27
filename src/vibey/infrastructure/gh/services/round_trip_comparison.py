# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Compare a restored repository's capture with the snapshot it came from (#1575)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.models.replay_plan import ReplayPlan
from vibey.infrastructure.gh.models.replay_report import ReplayReport
from vibey.infrastructure.gh.models.round_trip_difference import RoundTripDifference
from vibey.infrastructure.gh.services.interfaces.restored_body_interface import (
    RestoredBodyInterface,
)
from vibey.infrastructure.gh.services.interfaces.round_trip_comparison_interface import (
    RoundTripComparisonInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.restored_body import RestoredBody


class RoundTripComparison(RoundTripComparisonInterface):
    """Content must match once ids are mapped. What cannot round-trip is not compared here:
    the replay names it in its exclusions."""

    #: The field of a target payload that the mapping's `target_key` names.
    KEYS = {"label": "name", "issue": "number", "comment": "id"}

    def __init__(self, body: RestoredBodyInterface | None = None) -> None:
        self._body = body or RestoredBody()

    def compare(
        self, plan: ReplayPlan, report: ReplayReport, target: SnapshotStoreInterface
    ) -> tuple[RoundTripDifference, ...]:
        differences: list[RoundTripDifference] = []
        mapped = {(o.forge_class, o.source_id): o for o in report.objects}
        sources = {"label": plan.labels, "issue": plan.issues, "comment": plan.comments}
        for forge_class, records in sources.items():
            key = self.KEYS[forge_class]
            found = {
                str(record["payload"].get(key)): record["payload"]
                for record in target.records(forge_class)
            }
            expected_keys: set[str] = set()
            for record in records:
                source_id = str(record["native_id"])
                landed = mapped.get((forge_class, source_id))
                payload = found.get(landed.target_key) if landed else None
                if landed is None or payload is None:
                    differences.append(
                        RoundTripDifference(forge_class, source_id, "missing", "present", "absent")
                    )
                    continue
                expected_keys.add(landed.target_key)
                wanted = self._content(forge_class, record["payload"])
                actual = self._content(forge_class, payload)
                if forge_class == "comment":
                    wanted["issue"] = landed.parent_key
                    actual["issue"] = str(payload.get("issue_url") or "").rsplit("/", 1)[-1]
                differences.extend(
                    RoundTripDifference(forge_class, source_id, name, value, actual[name])
                    for name, value in wanted.items()
                    if actual[name] != value
                )
            if forge_class != "label":
                differences.extend(
                    RoundTripDifference(forge_class, extra, "unexpected", "absent", "present")
                    for extra in sorted(set(found) - expected_keys)
                )
        return tuple(differences)

    def _content(self, forge_class: str, payload: Mapping[str, Any]) -> dict[str, str]:
        if forge_class == "label":
            return {
                "name": str(payload.get("name")),
                "color": str(payload.get("color") or "").lstrip("#").lower(),
                "description": str(payload.get("description") or ""),
            }
        content = {"body": self._body.original(str(payload.get("body") or ""))}
        if forge_class == "issue":
            content["title"] = str(payload.get("title") or "")
            content["state"] = str(payload.get("state") or "")
            content["labels"] = ", ".join(
                sorted(str(label["name"]) for label in payload.get("labels") or ())
            )
        return content
