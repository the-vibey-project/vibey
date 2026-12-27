# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Restore a forge snapshot into a clean target repository (#1575, slice S5 of #136)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from vibey.infrastructure.gh.models.replay_exclusion import ReplayExclusion
from vibey.infrastructure.gh.models.replay_plan import ReplayPlan
from vibey.infrastructure.gh.models.replay_report import ReplayReport
from vibey.infrastructure.gh.models.replayed_object import ReplayedObject
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_replay_interface import (
    ForgeReplayInterface,
)
from vibey.infrastructure.gh.services.interfaces.restored_body_interface import (
    RestoredBodyInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.restored_body import RestoredBody


class ForgeReplay(ForgeReplayInterface):
    """Writes labels, issues, their comments and their open or closed state.

    The target must hold no issue or comment but those an earlier run restored. Each restored
    body names its source object, so a run that stopped part way is finished by running again.
    """

    REPLAYED: ClassVar[tuple[str, ...]] = ("label", "issue", "comment")
    #: Why a class held by the snapshot is not written. A class not named here has no write.
    UNWRITTEN: ClassVar[Mapping[str, str]] = {
        "change-request": "needs its branches in git first; mirror the repository",
        "review": "the adapter has no verb that writes a review as its author",
        "review-comment": "hangs on a diff of a change request that is not restored",
        "milestone": "the adapter has no verb that creates a milestone",
        "release": "the adapter's release verb cannot set a release's notes",
        "tag": "a tag is git itself; `git clone --mirror` carries it",
        "repository-metadata": "repository settings are declared in the repository, not replayed",
    }
    #: What a restored label, issue or comment cannot keep.
    LOST_FIELDS: ClassVar[tuple[ReplayExclusion, ...]] = (
        ReplayExclusion("ids and numbers", "assigned by the target; mapped, not preserved"),
        ReplayExclusion(
            "authors", "the token's account writes; the source author is in the header"
        ),
        ReplayExclusion(
            "timestamps", "set by the target; the source creation time is in the header"
        ),
        ReplayExclusion(
            "assignees and issue milestones", "accounts and milestones are not restored"
        ),
        ReplayExclusion("reactions and edit history", "not held by the snapshot's write verbs"),
    )

    def __init__(
        self,
        target: ForgeAdapterInterface,
        *,
        body: RestoredBodyInterface | None = None,
        per_page: int = 50,
        max_pages: int = 10_000,
    ) -> None:
        self._target = target
        self._body = body or RestoredBody()
        self._per_page = per_page
        self._max_pages = max_pages

    def plan(self, source: SnapshotStoreInterface, forge: str, repository: str) -> ReplayPlan:
        issues = tuple(
            sorted(
                (r for r in self._latest(source, "issue") if not r["payload"].get("pull_request")),
                key=lambda r: int(r["payload"]["number"]),
            )
        )
        numbers = {int(r["payload"]["number"]) for r in issues}
        every = self._latest(source, "comment")
        comments = tuple(
            sorted(
                (r for r in every if self._issue_of(r["payload"]) in numbers),
                key=lambda r: (str(r["payload"].get("created_at")), str(r["native_id"])),
            )
        )
        exclusions = list(self.LOST_FIELDS)
        if len(every) > len(comments):
            reason = "on a change request or an issue the snapshot does not hold"
            exclusions.append(ReplayExclusion(f"comment ({len(every) - len(comments)})", reason))
        for spec in ForgeSnapshot.classes():
            if spec.name in self.REPLAYED:
                continue
            held = len(self._latest(source, spec.name))
            if held:
                reason = self.UNWRITTEN.get(spec.name, "there is no replay write for this class")
                exclusions.append(ReplayExclusion(f"{spec.name} ({held})", reason))
        labels = tuple(self._latest(source, "label"))
        return ReplayPlan(forge, repository, labels, issues, comments, tuple(exclusions))

    def replay(self, plan: ReplayPlan) -> ReplayReport:
        objects: list[ReplayedObject] = []
        problem = self._write(plan, objects)
        return ReplayReport(tuple(objects), plan.exclusions, problem)

    def _write(self, plan: ReplayPlan, objects: list[ReplayedObject]) -> str:
        restored: dict[str, str] = {}
        for forge_class, key in (("issue", "number"), ("comment", "id")):
            rows, problem = self._listed(forge_class)
            if problem:
                return problem
            for row in rows:
                marker = self._body.marked(str(row.get("body") or ""))
                if not marker:
                    return (
                        f"the target already holds a {forge_class} this replay did not write"
                        f" ({key} {row.get(key)}); restore into an empty repository"
                    )
                restored[marker] = str(row.get(key))
        return (
            self._labels(plan, objects)
            or self._issues(plan, objects, restored)
            or self._comments(plan, objects, restored)
        )

    def _labels(self, plan: ReplayPlan, objects: list[ReplayedObject]) -> str:
        for record in plan.labels:
            payload = record["payload"]
            name = str(payload["name"])
            done, problem = self._target.create_label(
                name,
                colour=str(payload.get("color") or "").lstrip("#"),
                description=str(payload.get("description") or ""),
                update_existing=True,
            )
            if not done:
                return f"label {name!r}: {problem}"
            objects.append(ReplayedObject("label", str(record["native_id"]), name))
        return ""

    def _issues(
        self, plan: ReplayPlan, objects: list[ReplayedObject], restored: Mapping[str, str]
    ) -> str:
        for record in plan.issues:
            payload = record["payload"]
            key = restored.get(self._body.marker(plan.forge, plan.repository, record))
            if key is None:
                number, problem = self._target.create_issue(
                    str(payload.get("title") or ""),
                    self._body.compose(plan.forge, plan.repository, record),
                    [str(label["name"]) for label in payload.get("labels") or ()],
                )
                if number is None:
                    return f"issue #{payload['number']}: {problem}"
                key = str(number)
            objects.append(ReplayedObject("issue", str(record["native_id"]), key))
            if payload.get("state") == "closed":
                done, problem = self._target.close_issue(int(key))
                if not done:
                    return f"closing issue #{payload['number']}: {problem}"
        return ""

    def _comments(
        self, plan: ReplayPlan, objects: list[ReplayedObject], restored: Mapping[str, str]
    ) -> str:
        landed = {o.source_id: o.target_key for o in objects if o.forge_class == "issue"}
        numbers = {int(r["payload"]["number"]): landed[str(r["native_id"])] for r in plan.issues}
        for record in plan.comments:
            parent = numbers[self._issue_of(record["payload"])]
            key = restored.get(self._body.marker(plan.forge, plan.repository, record))
            if key is None:
                key, problem = self._target.create_issue_comment(
                    int(parent), self._body.compose(plan.forge, plan.repository, record)
                )
                if problem:
                    return f"comment {record['native_id']}: {problem}"
            objects.append(ReplayedObject("comment", str(record["native_id"]), key, parent))
        return ""

    def _listed(self, forge_class: str) -> tuple[list[dict[str, Any]], str]:
        """Every object of a class on the target. Only an empty page ends the walk."""
        rows: list[dict[str, Any]] = []
        for page in range(1, self._max_pages + 1):
            found, problem = self._target.list_artifacts(
                forge_class, page=page, limit=self._per_page
            )
            if problem or not found:
                return rows, problem
            rows.extend(found)
        return rows, f"the target listed more than {self._max_pages} pages of {forge_class}"

    @staticmethod
    def _latest(source: SnapshotStoreInterface, forge_class: str) -> list[Mapping[str, Any]]:
        latest: dict[str, Mapping[str, Any]] = {}
        for record in source.records(forge_class):
            latest[str(record["native_id"])] = record
        return list(latest.values())

    @staticmethod
    def _issue_of(payload: Mapping[str, Any]) -> int:
        """The number in a comment's `issue_url`; 0 for a comment that names no issue."""
        tail = str(payload.get("issue_url") or "").rstrip("/").rsplit("/", 1)[-1]
        return int(tail) if tail.isdigit() else 0
