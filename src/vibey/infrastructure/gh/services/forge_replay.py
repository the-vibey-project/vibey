# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Restore a forge snapshot into a clean target repository (#1575, slice S5 of #136)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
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
from vibey.infrastructure.gh.services.interfaces.forgejo_restore_interface import (
    ForgejoRestoreInterface,
)
from vibey.infrastructure.gh.services.interfaces.restored_body_interface import (
    RestoredBodyInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.restored_body import RestoredBody


class ForgeReplay(ForgeReplayInterface):
    """Writes every class the target's API lets a restore write, and names the rest.

    The target must hold no milestone, issue, change request, comment or release but those an
    earlier run restored. Each restored object names its source, so a run that stopped part way
    is finished by running again. A change request is opened only where both its branches are
    on the target, and a release only where its tag is: mirror the git history first.
    """

    REPLAYED: ClassVar[tuple[str, ...]] = (
        "label",
        "milestone",
        "tag",
        "release",
        "issue",
        "change-request",
        "comment",
        "review",
    )
    #: Why a class held by the snapshot is not written. Every class is here or in `REPLAYED`.
    UNWRITTEN: ClassVar[Mapping[str, str]] = {
        "review-comment": "hangs on a line of a diff whose position the target cannot be given",
        "repository-metadata": "repository settings are declared in the repository, not replayed",
        "commit-comment": "the target's API has no verb that creates one",
        "check-run": "the target's API has no verb that creates one",
        "commit-status": "writing one would assert that a check ran on the target; none did",
        "timeline-event": "the target writes its own timeline",
        "traffic": "visit counts are measured by the forge, not written to it",
        "workflow-run": "a run is made by running a workflow, not written",
        "ruleset": "rules are declared in the repository and reconciled, not replayed",
        "branch-protection": "rules are declared in the repository and reconciled, not replayed",
    }
    #: What a restored object cannot keep.
    LOST_FIELDS: ClassVar[tuple[ReplayExclusion, ...]] = (
        ReplayExclusion("ids and numbers", "assigned by the target; mapped, not preserved"),
        ReplayExclusion(
            "authors", "the token's account writes; the source author is in the header"
        ),
        ReplayExclusion(
            "timestamps", "set by the target; the source creation time is in the header"
        ),
        ReplayExclusion("assignees and issue milestones", "neither is attached to what it was on"),
        ReplayExclusion("reactions and edit history", "not held by the snapshot's write verbs"),
        ReplayExclusion(
            "review verdicts",
            "restored as comments naming the verdict; a restored review approves nothing",
        ),
        ReplayExclusion("release assets and tag messages", "the snapshot does not hold them"),
    )
    #: The classes whose unmarked objects make a target unclean, and each one's key and text.
    CLAIMED: ClassVar[tuple[tuple[str, str, str], ...]] = (
        ("milestone", "title", "description"),
        ("issue", "number", "body"),
        ("comment", "id", "body"),
        ("release", "tag_name", "body"),
        ("change-request", "number", "body"),
    )

    def __init__(
        self,
        target: ForgeAdapterInterface,
        restore: ForgejoRestoreInterface,
        *,
        body: RestoredBodyInterface | None = None,
    ) -> None:
        self._target = target
        self._restore = restore
        self._body = body or RestoredBody()

    def plan(self, source: SnapshotStoreInterface, forge: str, repository: str) -> ReplayPlan:
        exclusions = list(self.LOST_FIELDS)
        issues = self._numbered(
            r for r in self._latest(source, "issue") if not r["payload"].get("pull_request")
        )
        pulls = self._latest(source, "change-request")
        merged = [r for r in pulls if r["payload"].get("merged_at") or r["payload"].get("merged")]
        forked = [
            r for r in pulls if r not in merged and not self._own_head(r["payload"], repository)
        ]
        requests = self._numbered(r for r in pulls if r not in merged and r not in forked)
        self._left(
            exclusions,
            "change-request, merged",
            len(merged),
            "the API marks one merged only by merging it, which rewrites the target's git",
        )
        self._left(
            exclusions,
            "change-request, from a fork",
            len(forked),
            "its head branch is not in the repository, or names none",
        )
        numbers = {int(r["payload"]["number"]) for r in (*issues, *requests)}
        every = self._latest(source, "comment")
        comments = self._dated(
            (r for r in every if self._parent(r["payload"], "issue_url") in numbers), "created_at"
        )
        self._left(
            exclusions,
            "comment",
            len(every) - len(comments),
            "on a change request or an issue that is not restored",
        )
        requested = {int(r["payload"]["number"]) for r in requests}
        all_reviews = self._latest(source, "review")
        reviews = self._dated(
            (
                r
                for r in all_reviews
                if r["payload"].get("state") != "PENDING"
                and self._parent(r["payload"], "pull_request_url") in requested
            ),
            "submitted_at",
        )
        self._left(
            exclusions,
            "review",
            len(all_reviews) - len(reviews),
            "pending, or on a change request that is not restored",
        )
        for spec in ForgeSnapshot.classes():
            if spec.name not in self.REPLAYED:
                held = len(self._latest(source, spec.name))
                self._left(exclusions, spec.name, held, self.UNWRITTEN[spec.name])
        return ReplayPlan(
            forge,
            repository,
            labels=tuple(self._latest(source, "label")),
            issues=issues,
            comments=comments,
            exclusions=tuple(exclusions),
            milestones=tuple(self._latest(source, "milestone")),
            tags=tuple(self._latest(source, "tag")),
            releases=tuple(self._latest(source, "release")),
            change_requests=requests,
            reviews=reviews,
        )

    def replay(self, plan: ReplayPlan) -> ReplayReport:
        objects: list[ReplayedObject] = []
        skipped: dict[tuple[str, str], ReplayExclusion] = {}
        problem = self._write(plan, objects, skipped)
        exclusions = (*plan.exclusions, *skipped.values())
        return ReplayReport(tuple(objects), exclusions, problem, tuple(skipped))

    def _write(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        restored: dict[str, str] = {}
        for forge_class, key, text in (*self.CLAIMED, ("review", "id", "body")):
            rows, problem = self._restore.listing(forge_class)
            if problem:
                return problem
            for row in rows:
                marker = self._body.marked(str(row.get(text) or ""))
                if marker:
                    restored[marker] = str(row.get(key))
                elif forge_class != "review":
                    return (
                        f"the target already holds a {forge_class} this replay did not write"
                        f" ({key} {row.get(key)}); restore into an empty repository"
                    )
        return (
            self._labels(plan, objects)
            or self._milestones(plan, objects, restored)
            or self._tags(plan, objects, skipped)
            or self._releases(plan, objects, restored, skipped)
            or self._issues(plan, objects, restored)
            or self._change_requests(plan, objects, restored, skipped)
            or self._comments(plan, objects, restored, skipped)
            or self._reviews(plan, objects, restored, skipped)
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

    def _milestones(
        self, plan: ReplayPlan, objects: list[ReplayedObject], restored: Mapping[str, str]
    ) -> str:
        for record in plan.milestones:
            payload = record["payload"]
            title = str(payload.get("title") or "")
            if self._body.marker(plan.forge, plan.repository, record) not in restored:
                done, problem = self._restore.create_milestone(
                    title,
                    self._body.compose(plan.forge, plan.repository, record, field="description"),
                    str(payload.get("state") or "open"),
                    payload.get("due_on"),
                )
                if not done:
                    return f"milestone {title!r}: {problem}"
            objects.append(ReplayedObject("milestone", str(record["native_id"]), title))
        return ""

    def _tags(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        for record in plan.tags:
            payload = record["payload"]
            name = str(payload["name"])
            wanted = str((payload.get("commit") or {}).get("sha") or "")
            held, problem = self._restore.tag_commit(name)
            if problem:
                return f"tag {name!r}: {problem}"
            if not held:
                there, problem = self._restore.has_commit(wanted) if wanted else (False, "")
                if problem:
                    return f"tag {name!r}: {problem}"
                if not there:
                    self._skip(skipped, "tag", record, name, "its commit is not on the target")
                    continue
                done, problem = self._target.create_tag(name, wanted)
                if not done:
                    return f"tag {name!r}: {problem}"
            elif held != wanted:
                reason = "the target holds it at another commit; a tag is never moved"
                self._skip(skipped, "tag", record, name, reason)
                continue
            objects.append(ReplayedObject("tag", str(record["native_id"]), name))
        return ""

    def _releases(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        restored: Mapping[str, str],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        for record in plan.releases:
            payload = record["payload"]
            tag = str(payload.get("tag_name") or "")
            if self._body.marker(plan.forge, plan.repository, record) not in restored:
                held, problem = self._restore.tag_commit(tag) if tag else ("", "")
                if problem:
                    return f"release {tag!r}: {problem}"
                if not held:
                    reason = "its tag is not on the target, and a release must not invent one"
                    self._skip(skipped, "release", record, tag, reason)
                    continue
                done, problem = self._restore.create_release(
                    tag,
                    title=str(payload.get("name") or ""),
                    body=self._body.compose(plan.forge, plan.repository, record),
                    draft=bool(payload.get("draft")),
                    prerelease=bool(payload.get("prerelease")),
                )
                if not done:
                    return f"release {tag!r}: {problem}"
            objects.append(ReplayedObject("release", str(record["native_id"]), tag))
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

    def _change_requests(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        restored: Mapping[str, str],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        for record in plan.change_requests:
            payload = record["payload"]
            what = f"#{payload['number']}"
            key = restored.get(self._body.marker(plan.forge, plan.repository, record))
            if key is None:
                base = str(payload["base"]["ref"])
                head = str(payload["head"]["ref"])
                absent, problem = self._absent_branches((base, head))
                if problem:
                    return f"change request {what}: {problem}"
                if absent:
                    reason = f"branch {absent} is not on the target"
                    self._skip(skipped, "change-request", record, what, reason)
                    continue
                number, problem = self._target.create_change_request(
                    base=base,
                    head=head,
                    title=str(payload.get("title") or ""),
                    body=self._body.compose(plan.forge, plan.repository, record),
                )
                if number is None:
                    if not problem.startswith(("Forgejo API error 409", "Forgejo API error 422")):
                        return f"change request {what}: {problem}"
                    reason = f"the target refused it: {problem}"
                    self._skip(skipped, "change-request", record, what, reason)
                    continue
                key = str(number)
            objects.append(ReplayedObject("change-request", str(record["native_id"]), key))
            for label in payload.get("labels") or ():
                done, problem = self._target.add_label(int(key), str(label["name"]))
                if not done:
                    return f"labelling change request {what}: {problem}"
            if payload.get("state") == "closed":
                done, problem = self._target.close_change_request(int(key))
                if not done:
                    return f"closing change request {what}: {problem}"
        return ""

    def _comments(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        restored: Mapping[str, str],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        numbers = self._landed((*plan.issues, *plan.change_requests), objects)
        for record in plan.comments:
            parent = numbers.get(self._parent(record["payload"], "issue_url"))
            native = str(record["native_id"])
            if parent is None:
                reason = "its change request was not restored"
                self._skip(skipped, "comment", record, native, reason)
                continue
            key = restored.get(self._body.marker(plan.forge, plan.repository, record))
            if key is None:
                key, problem = self._target.create_issue_comment(
                    int(parent), self._body.compose(plan.forge, plan.repository, record)
                )
                if problem:
                    return f"comment {native}: {problem}"
            objects.append(ReplayedObject("comment", native, key, parent))
        return ""

    def _reviews(
        self,
        plan: ReplayPlan,
        objects: list[ReplayedObject],
        restored: Mapping[str, str],
        skipped: dict[tuple[str, str], ReplayExclusion],
    ) -> str:
        numbers = self._landed(plan.change_requests, objects)
        for record in plan.reviews:
            payload = record["payload"]
            parent = numbers.get(self._parent(payload, "pull_request_url"))
            native = str(record["native_id"])
            if parent is None:
                self._skip(skipped, "review", record, native, "its change request was not restored")
                continue
            key = restored.get(self._body.marker(plan.forge, plan.repository, record))
            if key is None:
                verdict = payload.get("state") or "unknown"
                note = f"Source verdict: {verdict}. This comment approves nothing."
                key, problem = self._restore.create_review(
                    int(parent),
                    self._body.compose(plan.forge, plan.repository, record, note=note),
                )
                if problem:
                    return f"review {native}: {problem}"
            objects.append(ReplayedObject("review", native, key, parent))
        return ""

    def _absent_branches(self, branches: tuple[str, ...]) -> tuple[str, str]:
        """The first branch the target lacks, and a problem."""
        for branch in branches:
            there, problem = self._restore.has_branch(branch)
            if problem or not there:
                return ("" if problem else branch), problem
        return "", ""

    @staticmethod
    def _landed(
        records: tuple[Mapping[str, Any], ...], objects: list[ReplayedObject]
    ) -> dict[int, str]:
        """Source number to target number, for each issue or change request written."""
        keys = {
            (o.forge_class, o.source_id): o.target_key
            for o in objects
            if o.forge_class in ("issue", "change-request")
        }
        return {
            int(r["payload"]["number"]): keys[(r["class"], str(r["native_id"]))]
            for r in records
            if (r["class"], str(r["native_id"])) in keys
        }

    @staticmethod
    def _skip(
        skipped: dict[tuple[str, str], ReplayExclusion],
        forge_class: str,
        record: Mapping[str, Any],
        what: str,
        reason: str,
    ) -> None:
        subject = ReplayExclusion(f"{forge_class} {what}", reason)
        skipped[(forge_class, str(record["native_id"]))] = subject

    @staticmethod
    def _left(exclusions: list[ReplayExclusion], subject: str, held: int, reason: str) -> None:
        if held:
            exclusions.append(ReplayExclusion(f"{subject} ({held})", reason))

    @staticmethod
    def _numbered(records: Iterable[Mapping[str, Any]]) -> tuple[Mapping[str, Any], ...]:
        return tuple(sorted(records, key=lambda r: int(r["payload"]["number"])))

    @staticmethod
    def _dated(records: Iterable[Mapping[str, Any]], field: str) -> tuple[Mapping[str, Any], ...]:
        return tuple(
            sorted(records, key=lambda r: (str(r["payload"].get(field)), str(r["native_id"])))
        )

    @staticmethod
    def _own_head(payload: Mapping[str, Any], repository: str) -> bool:
        head = payload.get("head") or {}
        return (head.get("repo") or {}).get("full_name") == repository

    @staticmethod
    def _latest(source: SnapshotStoreInterface, forge_class: str) -> list[Mapping[str, Any]]:
        latest: dict[str, Mapping[str, Any]] = {}
        for record in source.records(forge_class):
            latest[str(record["native_id"])] = record
        return list(latest.values())

    @staticmethod
    def _parent(payload: Mapping[str, Any], field: str) -> int:
        """The number a comment's or review's URL ends with; 0 for one that names none."""
        tail = str(payload.get(field) or "").rstrip("/").rsplit("/", 1)[-1]
        return int(tail) if tail.isdigit() else 0
