# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge-snapshot`: the forge's own state, read out into plain files the project owns.

A project's code is in git and survives any host. Its issues, pull requests, reviews and
releases are not: they live in the forge's database, and leave only on the forge's terms.
This is the first, deliberately small slice of vibey#136, which wants every one of them held
as a lossless record the project owns. It reads a repository and writes what it
finds to plain JSON Lines on disk:

- one file per artifact class, `<DIR>/<class>.jsonl`, append-only;
- each line one record: a forge-neutral envelope around the forge's native JSON, verbatim;
- each record sealed with a SHA-256 over its canonical form, and linked to the record before
  it in the same file, so a line removed, reordered or edited breaks the chain;
- `<DIR>/manifest.json`, naming what happened to every class — captured, could not look, or
  not selected — and every class it never captures, each with its reason.

It is read-only against the forge. The vibey ledger is a second store behind the same seam
(vibey#1573), which no command here uses yet. Only the envelope is neutral;
each payload stays exactly what the forge returned, so no meaning is lost to a translation
that a later slice might want to make differently. The schema is documented, human-first,
in `docs/forge-snapshot.md`.

Every call goes through a `ForgeAdapterInterface`, which answers with a problem string
rather than an empty list when the forge cannot be asked. That distinction is the point of
the whole command: a class it could not look at is recorded as such, its file untouched and
its resume point unmoved, and is never written down as having nothing in it.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.models.chain_head import ChainHead
from vibey.infrastructure.gh.services.interfaces.forge_inventory_interface import (
    ForgeInventoryInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface
from vibey.infrastructure.gh.services.interfaces.forge_snapshot_interface import (
    ForgeSnapshotInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.forge_class import ForgeClass


class ForgeSnapshot(ForgeSnapshotInterface):
    RECORD_SCHEMA = "vibey.forge-record/1"

    MANIFEST_SCHEMA = "vibey.forge-manifest/1"

    ENVELOPE_FIELDS = (
        "schema",
        "forge",
        "repository",
        "class",
        "native_class",
        "native_id",
        "captured_at",
        "payload",
        "payload_sha256",
        "prev",
        "sha256",
    )

    MANIFEST_FIELDS = (
        "schema",
        "record_schema",
        "forge",
        "repository",
        "captured_at",
        "since",
        "clock_skew_seconds",
        "complete",
        "resume_since",
        "classes",
        "excluded",
        "inventory",
    )

    CLASS_ENTRY_FIELDS = (
        "native_class",
        "status",
        "problem",
        "captured_at",
        "observed",
        "appended",
        "unchanged",
        "records",
        "head",
        "cursor",
    )

    MANIFEST_NAME = "manifest.json"

    RESUME = "resume"

    _REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")

    _MAX_PER_PAGE = 100

    @classmethod
    @functools.cache
    def classes(cls) -> tuple[ForgeClass, ...]:
        from vibey.infrastructure.gh.services.forge_class import ForgeClass

        return (
            ForgeClass(
                "issue",
                "issue",
                "repos/{repository}/issues?state=all&sort=updated&direction=asc&per_page={per_page}",
                since=True,
                cursor=True,
            ),
            ForgeClass(
                "comment",
                "issue_comment",
                "repos/{repository}/issues/comments?sort=updated&direction=asc&per_page={per_page}",
                since=True,
                cursor=True,
            ),
            ForgeClass(
                "change-request",
                "pull_request",
                "repos/{repository}/pulls?state=all&sort=updated&direction=desc&per_page={per_page}",
                cursor=True,
            ),
            ForgeClass(
                "review",
                "pull_request_review",
                "repos/{repository}/pulls/{number}/reviews?per_page={per_page}",
                cursor=True,
            ),
            ForgeClass(
                "review-comment",
                "pull_request_review_comment",
                "repos/{repository}/pulls/comments?sort=updated&direction=asc&per_page={per_page}",
                since=True,
                cursor=True,
            ),
            ForgeClass("label", "label", "repos/{repository}/labels?per_page={per_page}"),
            ForgeClass(
                "milestone",
                "milestone",
                "repos/{repository}/milestones?state=all&per_page={per_page}",
            ),
            ForgeClass("release", "release", "repos/{repository}/releases?per_page={per_page}"),
            ForgeClass(
                "tag", "tag", "repos/{repository}/tags?per_page={per_page}", id_field="name"
            ),
            ForgeClass(
                "repository-metadata",
                "repository",
                "repos/{repository}",
                redact=("temp_clone_token",),
            ),
            ForgeClass(
                "commit-comment",
                "commit_comment",
                "repos/{repository}/comments?per_page={per_page}",
            ),
            ForgeClass(
                "check-run",
                "check_run",
                "repos/{repository}/commits/{sha}/check-runs?filter=all&per_page={per_page}",
                cursor=True,
            ),
            ForgeClass(
                "commit-status",
                "status",
                "repos/{repository}/commits/{sha}/statuses?per_page={per_page}",
                cursor=True,
            ),
            ForgeClass(
                "timeline-event",
                "timeline_event",
                "repos/{repository}/issues/{number}/timeline?per_page={per_page}",
                cursor=True,
                # A `committed` event carries its authors' addresses (7.c; SD-01 section 1).
                redact=("author.email", "committer.email"),
            ),
            # No cursor: walked whole every capture, the forge's own window being the bound.
            ForgeClass("traffic", "traffic", "repos/{repository}/traffic"),
            ForgeClass(
                "workflow-run",
                "workflow_run",
                "repos/{repository}/actions/runs?per_page={per_page}",
                cursor=True,
                redact=("head_commit.author.email", "head_commit.committer.email"),
            ),
            ForgeClass(
                "ruleset",
                "repository_ruleset",
                "repos/{repository}/rulesets?includes_parents=true&per_page={per_page}",
            ),
            ForgeClass(
                "branch-protection",
                "branch_protection",
                "repos/{repository}/branches?protected=true&per_page={per_page}",
                id_field="name",
            ),
        )

    EXCLUDED: tuple[tuple[str, str], ...] = (
        ("review-thread", "Whether a review thread is resolved exists only in the GraphQL API."),
        ("reaction", "Who reacted is one call per item."),
        ("edit-history", "Earlier versions of an edited body are not read."),
        ("single-item-detail", "Some fields exist only when one item is fetched by number."),
        ("deletion", "A deleted artifact is never returned again."),
        ("release-asset-content", "Asset bytes themselves are not downloaded."),
        ("discussion", "Discussions exist only in the GraphQL API."),
        ("project", "Projects belong to a user or an organisation."),
        ("collaborator", "Collaborators and their permissions are not read."),
        ("git-object", "Commits, trees, blobs are the git repository itself."),
        ("wiki", "The wiki is a git repository of its own."),
        ("deployment", "Deployments and environments are not read."),
        ("webhook", "Repository webhooks need administration permission."),
        ("secret", "Secrets are write-only by design."),
        ("variable", "Actions variables are not read."),
        ("security-alert", "Security alerts are permission-gated."),
        ("package", "Packages belong to the owning account."),
        ("stargazer-watcher-fork", "Stars, watchers and forks are other accounts' relationships."),
        ("pages", "The GitHub Pages site configuration is not read."),
        ("sub-issue", "Sub-issue links and issue types are not read."),
        ("pinned-issue", "Which issues are pinned exists only in the GraphQL API."),
        ("autolink", "Autolink references need administration permission."),
        ("deploy-key", "Deploy keys need administration permission."),
        ("custom-property", "Repository custom properties are set by the organisation."),
        ("app-installation", "Which apps are installed on a repository is an account setting."),
        ("attestation", "Build attestations are signed by the workflow that made them."),
        ("codespace", "Codespaces and coding agents are per-user working environments."),
        ("dependency-graph", "The dependency graph is derived from the files in the repository."),
        ("dispatch", "A repository dispatch is a write-only trigger."),
        ("import", "A source import is a migration job, not repository history."),
        ("interaction-limit", "Interaction limits are a temporary moderation setting."),
        ("mirror", "Mirror configuration holds credentials for another host."),
        ("notification", "Notifications belong to the account reading them."),
        ("repository-event", "The activity feed repeats events the artifact classes already hold."),
        ("signing-key", "Signing keys are account material."),
        ("time-tracking", "Tracked time is read one issue at a time."),
        ("attachment", "Files attached to issues and comments are not downloaded."),
        ("git-hook", "Server-side Git hooks need administration permission."),
        ("issue-dependency", "Which issues block or depend on which is not read."),
        ("runner", "Registered runners are machines, not repository history."),
    )

    _NOT_SELECTED = "not selected for this capture; its file and its chain were left untouched"

    BREAK_KINDS = (
        "malformed",
        "non-canonical",
        "bad-seal",
        "bad-payload",
        "broken-link",
        "head-mismatch",
        "manifest-behind",
        "missing-file",
        "unlisted-file",
        "manifest-unreadable",
    )

    _RECORD_FAULTS = {
        "malformed": "is not a {schema} {forge_class} record",
        "non-canonical": "is not in canonical form",
        "bad-seal": "has an invalid sha256",
        "bad-payload": "has an invalid payload_sha256",
        "broken-link": "does not link to the preceding record",
    }

    @staticmethod
    def canonical_bytes(value: object) -> bytes:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()

    @staticmethod
    def digest(value: object) -> str:
        return hashlib.sha256(ForgeSnapshot.canonical_bytes(value)).hexdigest()

    @staticmethod
    def moment(value: str) -> datetime:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)

    @staticmethod
    def stamp(value: datetime) -> str:
        return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def __init__(
        self,
        reader: ForgeReaderInterface,
        store: SnapshotStoreInterface,
        *,
        clock: Callable[[], datetime] | None = None,
        clock_skew: timedelta = timedelta(minutes=5),
        excluded: Sequence[tuple[str, str]] = EXCLUDED,
        inventory: ForgeInventoryInterface | None = None,
    ) -> None:
        if clock_skew < timedelta(0):
            raise ValueError(f"clock_skew must not be negative: {clock_skew}")
        self._reader = reader
        self._store = store
        self._clock = clock if clock is not None else partial(datetime.now, UTC)
        self._clock_skew = clock_skew
        self._excluded = tuple(excluded)
        self._inventory = inventory

    def capture(
        self,
        *,
        classes: Sequence[str] | None = None,
        since: str | None = None,
    ) -> dict[str, Any]:
        selected = self._select(classes)
        previous = self._store.manifest() or {}
        since = self._since(since, previous)
        chains = {spec.name: self._store.chain(spec.name) for spec in ForgeSnapshot.classes()}
        began = self._clock()
        started = ForgeSnapshot.stamp(began)
        floor = ForgeSnapshot.stamp(began - self._clock_skew)
        entries: dict[str, dict[str, Any]] = {}
        for spec in ForgeSnapshot.classes():
            prior = self._prior_cursor(previous, spec.name)
            if spec.name not in selected:
                entries[spec.name] = self._entry(spec, "not-selected", chains[spec.name], prior)
                continue
            captured_at = ForgeSnapshot.stamp(self._clock())
            read = self._reader.read(spec.name, since)
            if read.problem:
                entries[spec.name] = self._entry(
                    spec,
                    "could-not-look",
                    chains[spec.name],
                    prior,
                    captured_at=captured_at,
                    problem=read.problem,
                )
                continue
            outcome = self._store.append(
                spec.name, spec.native_class, captured_at, read.observations
            )
            entries[spec.name] = {
                **self._entry(
                    spec,
                    "captured",
                    ChainHead(outcome.records, outcome.head),
                    self._cursor(prior, since, read.high_water, floor, read.hold)
                    if spec.cursor
                    else None,
                    captured_at=captured_at,
                ),
                "observed": len(read.observations),
                "appended": outcome.appended,
                "unchanged": outcome.unchanged,
            }
        cursors = [entries[spec.name]["cursor"] for spec in ForgeSnapshot.classes() if spec.cursor]
        inventory = self._accounting()
        manifest: dict[str, Any] = {
            "schema": ForgeSnapshot.MANIFEST_SCHEMA,
            "record_schema": ForgeSnapshot.RECORD_SCHEMA,
            "forge": self._reader.forge,
            "repository": self._reader.repository,
            "captured_at": started,
            "since": since,
            "clock_skew_seconds": int(self._clock_skew.total_seconds()),
            "complete": all(entries[name]["status"] == "captured" for name in selected)
            and (inventory is None or inventory["unaccounted"] == []),
            "resume_since": (
                min(cursors, key=ForgeSnapshot.moment)
                if all(cursor is not None for cursor in cursors)
                else None
            ),
            "classes": entries,
            "excluded": [{"class": name, "reason": reason} for name, reason in self._excluded]
            + [
                {"class": spec.name, "reason": ForgeSnapshot._NOT_SELECTED}
                for spec in ForgeSnapshot.classes()
                if spec.name not in selected
            ],
            "inventory": inventory,
        }
        self._store.write_manifest(manifest)
        return manifest

    def _accounting(self) -> dict[str, Any] | None:
        """Hold every class the forge's API exposes to this capture's two lists (#1571).

        `unaccounted` is the inventoried classes that are neither captured nor excluded; it is
        `None`, not empty, for a forge nobody inventoried, because a list that was never made
        cannot be said to be covered. Without an inventory there is nothing to say, and the
        manifest says so with `None` rather than by leaving the claim out.
        """
        if self._inventory is None:
            return None
        forge = self._reader.forge
        exposed = self._inventory.classes(forge)
        homes = {spec.name for spec in ForgeSnapshot.classes()} | {
            name for name, _ in self._excluded
        }
        return {
            "sha256": self._inventory.sha256,
            "verified": self._inventory.verified(forge),
            "unaccounted": None if exposed is None else sorted(set(exposed) - homes),
        }

    @staticmethod
    def _select(classes: Sequence[str] | None) -> frozenset[str]:
        from vibey.infrastructure.gh.services.forge_class import ForgeClass

        if classes is None:
            return frozenset(spec.name for spec in ForgeSnapshot.classes())
        if not classes:
            raise ValueError("no artifact class selected")
        return frozenset(ForgeClass.named(name).name for name in classes)

    @staticmethod
    def _since(since: str | None, previous: Mapping[str, Any]) -> str | None:
        if since == ForgeSnapshot.RESUME:
            resume = previous.get("resume_since")
            since = resume if isinstance(resume, str) else None
        if since is None:
            return None
        try:
            return ForgeSnapshot.stamp(ForgeSnapshot.moment(since))
        except ValueError as error:
            raise ValueError(f"not an ISO 8601 moment: {since!r}") from error

    @staticmethod
    def _cursor(
        prior: str | None,
        since: str | None,
        high_water: str | None,
        floor: str,
        hold: str | None = None,
    ) -> str | None:
        if since is not None and (
            prior is None or ForgeSnapshot.moment(since) > ForgeSnapshot.moment(prior)
        ):
            return prior
        latest = ForgeSnapshot._latest(prior, high_water, floor)
        # A hold only ever pulls a cursor back, never pushes it forward.
        if (
            hold is not None
            and latest is not None
            and ForgeSnapshot.moment(hold) < ForgeSnapshot.moment(latest)
        ):
            return hold
        return latest

    @staticmethod
    def _prior_cursor(previous: Mapping[str, Any], name: str) -> str | None:
        classes = previous.get("classes")
        entry = classes.get(name) if isinstance(classes, dict) else None
        cursor = entry.get("cursor") if isinstance(entry, dict) else None
        return ForgeSnapshot._latest(cursor)

    @staticmethod
    def _latest(*values: object) -> str | None:
        moments: list[datetime] = []
        for value in values:
            if not isinstance(value, str):
                continue
            try:
                moments.append(ForgeSnapshot.moment(value))
            except ValueError:
                continue
        return ForgeSnapshot.stamp(max(moments)) if moments else None

    @staticmethod
    def _entry(
        spec: ForgeClass,
        status: str,
        chain: ChainHead,
        cursor: str | None,
        *,
        captured_at: str | None = None,
        problem: str = "",
    ) -> dict[str, Any]:
        return {
            "native_class": spec.native_class,
            "status": status,
            "problem": problem,
            "captured_at": captured_at,
            "observed": None,
            "appended": 0,
            "unchanged": 0,
            "records": chain.records,
            "head": chain.head,
            "cursor": cursor,
        }
