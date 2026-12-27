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
    KEYS = {
        "label": "name",
        "milestone": "title",
        "tag": "name",
        "release": "tag_name",
        "issue": "number",
        "change-request": "number",
        "comment": "id",
        "review": "id",
    }
    #: Classes a target may hold more of: a mirrored repository brings its own.
    SHARED = ("label", "tag")
    #: The field naming what a comment or review hangs on.
    PARENTS = {"comment": "issue_url", "review": "pull_request_url"}

    def __init__(self, body: RestoredBodyInterface | None = None) -> None:
        self._body = body or RestoredBody()

    def compare(
        self, plan: ReplayPlan, report: ReplayReport, target: SnapshotStoreInterface
    ) -> tuple[RoundTripDifference, ...]:
        differences: list[RoundTripDifference] = []
        mapped = {(o.forge_class, o.source_id): o for o in report.objects}
        sources = {
            "label": plan.labels,
            "milestone": plan.milestones,
            "tag": plan.tags,
            "release": plan.releases,
            "issue": plan.issues,
            "change-request": plan.change_requests,
            "comment": plan.comments,
            "review": plan.reviews,
        }
        for forge_class, records in sources.items():
            key = self.KEYS[forge_class]
            found = {
                str(record["payload"].get(key)): record["payload"]
                for record in target.records(forge_class)
                # An issue listing names change requests too; they are compared as such.
                if not (forge_class == "issue" and record["payload"].get("pull_request"))
            }
            expected_keys: set[str] = set()
            for record in records:
                source_id = str(record["native_id"])
                if (forge_class, source_id) in report.skipped:
                    continue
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
                if forge_class in self.PARENTS:
                    url = str(payload.get(self.PARENTS[forge_class]) or "")
                    wanted["parent"] = landed.parent_key
                    actual["parent"] = url.rsplit("/", 1)[-1]
                differences.extend(
                    RoundTripDifference(forge_class, source_id, name, value, actual[name])
                    for name, value in wanted.items()
                    if actual[name] != value
                )
            if forge_class not in self.SHARED:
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
        if forge_class == "tag":
            return {"commit": str((payload.get("commit") or {}).get("sha") or "")}
        if forge_class == "milestone":
            return {
                "description": self._body.original(str(payload.get("description") or "")),
                "state": str(payload.get("state") or "open"),
            }
        content = {"body": self._body.original(str(payload.get("body") or ""))}
        if forge_class == "release":
            content["name"] = str(payload.get("name") or "")
            content["draft"] = str(bool(payload.get("draft")))
            content["prerelease"] = str(bool(payload.get("prerelease")))
        if forge_class in ("issue", "change-request"):
            content["title"] = str(payload.get("title") or "")
            content["state"] = str(payload.get("state") or "")
            content["labels"] = ", ".join(
                sorted(str(label["name"]) for label in payload.get("labels") or ())
            )
        if forge_class == "change-request":
            content["base"] = str((payload.get("base") or {}).get("ref") or "")
            content["head"] = str((payload.get("head") or {}).get("ref") or "")
        return content
