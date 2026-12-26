# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge-snapshot`: every class captured, chained, resumable, and honest about gaps.

No test here leaves the machine. `World` is a small GitHub: it holds a repository's issues,
comments, pull requests, reviews, review comments, labels, milestones, releases and tags as
the REST API returns them, and scripts the `fake_gh` on PATH (`conftest.FakeGh`) with the
exact command lines a capture makes, filtered and paged the way GitHub filters and pages.
The code under test therefore runs real processes with real argv, and a wrong path, a
missing `--slurp` or a lost `since` is an unscripted call that fails the test.

The chain is verified here independently of the code that wrote it: `verify` recomputes
every digest from the bytes on disk with nothing but `hashlib` and `json`, so the property
is proven, not echoed.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.break_model import BreakModel
from vibey.infrastructure.gh.models.break_model import BreakModel as BreakInterface
from vibey.infrastructure.gh.models.chain_head import ChainHead
from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
from vibey.infrastructure.gh.services.forge_class import ForgeClass
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.github_forge_reader import GithubForgeReader
from vibey.infrastructure.gh.services.github_state import GithubState
from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface
from vibey.infrastructure.gh.services.interfaces.forge_snapshot_interface import (
    ForgeSnapshotInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_verifier_interface import (
    SnapshotVerifierInterface,
)
from vibey.infrastructure.gh.services.record_checker import RecordChecker
from vibey.infrastructure.gh.services.snapshot_verifier import SnapshotVerifier
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes

REPO = "acme/widgets"
API = "https://api.github.com/repos/acme/widgets"
NAMES = tuple(spec.name for spec in ForgeSnapshot.classes())


def user(login: str, uid: int) -> dict[str, Any]:
    return {
        "login": login,
        "id": uid,
        "node_id": f"U_{uid}",
        "type": "User",
        "site_admin": False,
        "html_url": f"https://github.com/{login}",
    }


def reactions(url: str, **counts: int) -> dict[str, Any]:
    base = {k: 0 for k in ("+1", "-1", "laugh", "hooray", "confused", "heart", "rocket", "eyes")}
    base.update(counts)
    return {"url": f"{url}/reactions", "total_count": sum(base.values()), **base}


@dataclass
class World:
    """A GitHub repository's REST-visible state, scripted into `fake_gh` as GitHub serves it."""

    per_page: int = 100
    issues: list[dict[str, Any]] = field(default_factory=list)
    comments: list[dict[str, Any]] = field(default_factory=list)
    pulls: list[dict[str, Any]] = field(default_factory=list)
    reviews: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    review_comments: list[dict[str, Any]] = field(default_factory=list)
    labels: list[dict[str, Any]] = field(default_factory=list)
    milestones: list[dict[str, Any]] = field(default_factory=list)
    releases: list[dict[str, Any]] = field(default_factory=list)
    tags: list[dict[str, Any]] = field(default_factory=list)
    repository: dict[str, Any] = field(default_factory=dict)
    commit_comments: list[dict[str, Any]] = field(default_factory=list)
    check_runs: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    statuses: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    timelines: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    traffic: dict[str, Any] = field(default_factory=dict)
    workflow_runs: list[dict[str, Any]] = field(default_factory=list)
    rulesets: list[dict[str, Any]] = field(default_factory=list)
    protections: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def seeded(cls, per_page: int = 100) -> World:
        world = cls(per_page=per_page)
        ada, bo = user("ada", 1), user("bo", 2)
        bug = {
            "id": 101,
            "node_id": "LA_101",
            "name": "bug",
            "color": "d73a4a",
            "default": True,
            "description": "Something is broken",
            "url": f"{API}/labels/bug",
        }
        docs = {
            "id": 102,
            "node_id": "LA_102",
            "name": "docs",
            "color": "0075ca",
            "default": False,
            "description": "Documentation",
            "url": f"{API}/labels/docs",
        }
        world.labels = [bug, docs]
        world.milestones = [
            {
                "id": 301,
                "node_id": "MI_301",
                "number": 1,
                "title": "1.0",
                "state": "open",
                "description": "First release",
                "creator": ada,
                "open_issues": 1,
                "closed_issues": 0,
                "created_at": "2026-08-01T00:00:00Z",
                "updated_at": "2026-09-01T09:00:00Z",
                "closed_at": None,
                "due_on": None,
                "url": f"{API}/milestones/1",
            },
        ]
        world.issues = [
            {
                "id": 1001,
                "node_id": "I_1001",
                "number": 1,
                "title": "Crash on start",
                "state": "open",
                "state_reason": None,
                "locked": False,
                "user": ada,
                "labels": [bug],
                "assignees": [bo],
                "milestone": world.milestones[0],
                "comments": 1,
                "body": "It crashes. ✨ Ünïcode survives.",
                "author_association": "OWNER",
                "created_at": "2026-09-01T08:00:00Z",
                "updated_at": "2026-09-01T10:00:00Z",
                "closed_at": None,
                "reactions": reactions(f"{API}/issues/1", heart=2),
                "url": f"{API}/issues/1",
            },
            # On GitHub a pull request is also an issue, and the issues listing returns it.
            {
                "id": 1002,
                "node_id": "I_1002",
                "number": 2,
                "title": "Fix the crash",
                "state": "closed",
                "state_reason": None,
                "locked": False,
                "user": bo,
                "labels": [],
                "assignees": [],
                "milestone": None,
                "comments": 0,
                "body": "Fixes #1",
                "author_association": "CONTRIBUTOR",
                "created_at": "2026-09-02T08:00:00Z",
                "updated_at": "2026-09-02T12:00:00Z",
                "closed_at": "2026-09-02T12:00:00Z",
                "pull_request": {"url": f"{API}/pulls/2", "merged_at": "2026-09-02T12:00:00Z"},
                "reactions": reactions(f"{API}/issues/2"),
                "url": f"{API}/issues/2",
            },
        ]
        world.comments = [
            {
                "id": 5001,
                "node_id": "IC_5001",
                "user": bo,
                "body": "Seen it too.",
                "author_association": "CONTRIBUTOR",
                "created_at": "2026-09-01T09:30:00Z",
                "updated_at": "2026-09-01T09:30:00Z",
                "issue_url": f"{API}/issues/1",
                "reactions": reactions(f"{API}/issues/comments/5001"),
                "url": f"{API}/issues/comments/5001",
            },
        ]
        world.pulls = [
            {
                "id": 2002,
                "node_id": "PR_2002",
                "number": 2,
                "title": "Fix the crash",
                "state": "closed",
                "draft": False,
                "locked": False,
                "user": bo,
                "body": "Fixes #1",
                "labels": [],
                "requested_reviewers": [],
                "requested_teams": [],
                "head": {"ref": "fix/crash", "sha": "a" * 40},
                "base": {"ref": "develop", "sha": "b" * 40},
                "merge_commit_sha": "c" * 40,
                "author_association": "CONTRIBUTOR",
                "created_at": "2026-09-02T08:00:00Z",
                "updated_at": "2026-09-02T12:00:00Z",
                "closed_at": "2026-09-02T12:00:00Z",
                "merged_at": "2026-09-02T12:00:00Z",
                "url": f"{API}/pulls/2",
            },
        ]
        world.reviews = {
            2: [
                {
                    "id": 7001,
                    "node_id": "PRR_7001",
                    "user": ada,
                    "body": "Looks right.",
                    "state": "APPROVED",
                    "commit_id": "a" * 40,
                    "author_association": "OWNER",
                    "submitted_at": "2026-09-02T11:00:00Z",
                    "pull_request_url": f"{API}/pulls/2",
                },
            ]
        }
        world.review_comments = [
            {
                "id": 8001,
                "node_id": "PRRC_8001",
                "pull_request_review_id": 7001,
                "user": ada,
                "body": "nit: name this",
                "path": "src/app.py",
                "line": 12,
                "side": "RIGHT",
                "commit_id": "a" * 40,
                "diff_hunk": "@@ -1 +1 @@",
                "in_reply_to_id": None,
                "created_at": "2026-09-02T11:00:00Z",
                "updated_at": "2026-09-02T11:00:00Z",
                "reactions": reactions(f"{API}/pulls/comments/8001"),
                "pull_request_url": f"{API}/pulls/2",
                "url": f"{API}/pulls/comments/8001",
            },
        ]
        world.releases = [
            {
                "id": 9001,
                "node_id": "RE_9001",
                "tag_name": "v1.0.0",
                "name": "1.0.0",
                "draft": False,
                "prerelease": False,
                "author": ada,
                "body": "First.",
                "target_commitish": "main",
                "created_at": "2026-09-03T00:00:00Z",
                "published_at": "2026-09-03T00:05:00Z",
                "url": f"{API}/releases/9001",
                "assets": [
                    {
                        "id": 9101,
                        "name": "widgets-1.0.0.tar.gz",
                        "label": "",
                        "state": "uploaded",
                        "content_type": "application/gzip",
                        "size": 20480,
                        "download_count": 3,
                        "digest": "sha256:" + "d" * 64,
                        "uploader": ada,
                        "created_at": "2026-09-03T00:04:00Z",
                        "updated_at": "2026-09-03T00:04:30Z",
                        "browser_download_url": "https://github.com/acme/widgets/releases/download/"
                        "v1.0.0/widgets-1.0.0.tar.gz",
                    },
                ],
            },
        ]
        world.tags = [
            {
                "name": "v1.0.0",
                "node_id": "REF_v1",
                "commit": {"sha": "c" * 40, "url": f"{API}/commits/{'c' * 40}"},
                "zipball_url": f"{API}/zipball/refs/tags/v1.0.0",
                "tarball_url": f"{API}/tarball/refs/tags/v1.0.0",
            },
        ]
        world.repository = {
            "id": 42,
            "node_id": "R_42",
            "name": "widgets",
            "full_name": REPO,
            "private": False,
            "owner": ada,
            "description": "Widgets, made well.",
            "default_branch": "develop",
            "allow_squash_merge": True,
            "topics": ["widgets"],
            "temp_clone_token": None,
            "updated_at": "2026-09-02T12:00:00Z",
            "url": API,
        }
        world.commit_comments = [
            {
                "id": 4001,
                "node_id": "CC_4001",
                "user": bo,
                "body": "Why this constant?",
                "path": "src/app.py",
                "line": 12,
                "commit_id": "c" * 40,
                "created_at": "2026-09-02T13:00:00Z",
                "updated_at": "2026-09-02T13:00:00Z",
                "url": f"{API}/comments/4001",
            },
        ]
        head = "a" * 40
        world.check_runs = {
            head: [
                {
                    "id": 3001,
                    "head_sha": head,
                    "name": "gates",
                    "status": "completed",
                    "conclusion": "success",
                    "url": f"{API}/check-runs/3001",
                },
            ]
        }
        world.statuses = {
            head: [
                {
                    "id": 3501,
                    "state": "success",
                    "context": "ci/external",
                    "creator": ada,
                    "created_at": "2026-09-02T10:06:00Z",
                    "url": f"{API}/statuses/{head}",
                },
            ]
        }
        world.timelines = {
            1: [
                {
                    "id": 6001,
                    "node_id": "LE_6001",
                    "event": "labeled",
                    "actor": ada,
                    "label": {"name": "bug", "color": "d73a4a"},
                    "created_at": "2026-09-01T08:05:00Z",
                    "url": f"{API}/issues/events/6001",
                },
            ],
            2: [
                {
                    "event": "committed",
                    "sha": "a" * 40,
                    "node_id": "C_a",
                    "message": "Fix the crash",
                    "author": {"name": "Bo", "email": "bo@example.invalid"},
                    "committer": {"name": "Bo", "email": "bo@example.invalid"},
                    "html_url": f"https://github.com/{REPO}/commit/{'a' * 40}",
                },
            ],
        }
        world.traffic = {
            "views": {
                "count": 14,
                "uniques": 3,
                "views": [{"timestamp": "2026-09-09T00:00:00Z", "count": 14, "uniques": 3}],
            },
            "clones": {
                "count": 2,
                "uniques": 1,
                "clones": [{"timestamp": "2026-09-09T00:00:00Z", "count": 2, "uniques": 1}],
            },
            "referrers": [{"referrer": "github.com", "count": 9, "uniques": 2}],
            "paths": [{"path": "/acme/widgets", "title": "w", "count": 11, "uniques": 3}],
        }
        world.workflow_runs = [
            {
                "id": 2701,
                "node_id": "WFR_2701",
                "name": "CI",
                "status": "completed",
                "conclusion": "success",
                "head_sha": "a" * 40,
                "head_commit": {
                    "id": "a" * 40,
                    "message": "Fix the crash",
                    "author": {"name": "Bo", "email": "bo@example.invalid"},
                    "committer": {"name": "Bo", "email": "bo@example.invalid"},
                },
                "created_at": "2026-09-02T09:01:00Z",
                "updated_at": "2026-09-02T09:08:00Z",
                "url": f"{API}/actions/runs/2701",
            },
        ]
        world.rulesets = [
            {
                "id": 5001,
                "name": "develop",
                "target": "branch",
                "source_type": "Repository",
                "source": REPO,
                "enforcement": "active",
                "conditions": {"ref_name": {"include": ["refs/heads/develop"], "exclude": []}},
                "rules": [{"type": "pull_request"}, {"type": "non_fast_forward"}],
                "bypass_actors": [],
                "node_id": "RRS_5001",
                "created_at": "2026-08-01T00:00:00Z",
                "updated_at": "2026-09-01T00:00:00Z",
            },
        ]
        world.protections = {
            "main": {
                "url": f"{API}/branches/main/protection",
                "required_linear_history": {"enabled": True},
                "allow_force_pushes": {"enabled": False},
                "allow_deletions": {"enabled": False},
                "enforce_admins": {
                    "url": f"{API}/branches/main/protection/enforce_admins",
                    "enabled": True,
                },
            },
        }
        return world

    # -- the command lines a capture makes -------------------------------------------------

    def path(self, name: str, since: str | None = None, **extra: Any) -> str:
        spec = ForgeClass.named(name)
        text = spec.endpoint.format(repository=REPO, per_page=self.per_page, **extra)
        return f"{text}&since={since}" if spec.since and since is not None else text

    @staticmethod
    def listing(path: str) -> str:
        return f"api {path} --paginate --slurp"

    def page(self, number: int) -> str:
        return f"api {self.path('change-request')}&page={number}"

    # -- how GitHub answers them ---------------------------------------------------------

    def _pages(self, items: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
        chunks = [items[i : i + self.per_page] for i in range(0, len(items), self.per_page)]
        return chunks or [[]]

    @staticmethod
    def _since(items: Iterable[dict[str, Any]], since: str | None) -> list[dict[str, Any]]:
        chosen = [
            i
            for i in items
            if since is None or ForgeSnapshot.moment(i["updated_at"]) >= ForgeSnapshot.moment(since)
        ]
        return sorted(chosen, key=lambda i: i["updated_at"])

    def answers(self, *sinces: str | None) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for since in sinces or (None,):
            for name, items in (
                ("issue", self.issues),
                ("comment", self.comments),
                ("review-comment", self.review_comments),
            ):
                pages = self._pages(self._since(items, since))
                out[self.listing(self.path(name, since))] = {"out": json.dumps(pages)}
            runs = [
                run
                for run in self.workflow_runs
                if since is None
                or ForgeSnapshot.moment(run["created_at"]) >= ForgeSnapshot.moment(since)
            ]
            runs_path = self.path("workflow-run")
            if since is not None:
                runs_path += f"&created=%3E%3D{since}"
            wrapped_runs = [
                {"total_count": len(runs), "workflow_runs": page} for page in self._pages(runs)
            ]
            out[self.listing(runs_path)] = {"out": json.dumps(wrapped_runs)}
        for name, items in (
            ("label", self.labels),
            ("milestone", self.milestones),
            ("release", self.releases),
            ("tag", self.tags),
        ):
            out[self.listing(self.path(name))] = {"out": json.dumps(self._pages(items))}
        ordered = sorted(self.pulls, key=lambda p: str(p["updated_at"] or ""), reverse=True)
        pages = [ordered[i : i + self.per_page] for i in range(0, len(ordered), self.per_page)]
        for number, page in enumerate([*pages, []], start=1):
            out[self.page(number)] = {"out": json.dumps(page)}
        for pull in self.pulls:
            reviews = self._pages(self.reviews.get(pull["number"], []))
            out[self.listing(self.path("review", number=pull["number"]))] = {
                "out": json.dumps(reviews)
            }
        out[f"api {self.path('repository-metadata')}"] = {"out": json.dumps(self.repository)}
        out[self.listing(self.path("commit-comment"))] = {
            "out": json.dumps(self._pages(self.commit_comments))
        }
        for issue in self.issues:
            events = self._pages(self.timelines.get(issue["number"], []))
            out[self.listing(self.path("timeline-event", number=issue["number"]))] = {
                "out": json.dumps(events)
            }
        traffic = f"api repos/{REPO}/traffic"
        for name in ("views", "clones"):
            out[f"{traffic}/{name}?per=day"] = {"out": json.dumps(self.traffic.get(name, {}))}
        for name in ("referrers", "paths"):
            out[f"{traffic}/popular/{name}"] = {"out": json.dumps(self.traffic.get(name, []))}
        heads = [pull.get("head") for pull in self.pulls]
        shas = [h["sha"] for h in heads if isinstance(h, dict) and isinstance(h.get("sha"), str)]
        for sha in dict.fromkeys(shas):
            runs = self.check_runs.get(sha, [])
            wrapped = [{"total_count": len(runs), "check_runs": page} for page in self._pages(runs)]
            out[self.listing(self.path("check-run", sha=sha))] = {"out": json.dumps(wrapped)}
            out[self.listing(self.path("commit-status", sha=sha))] = {
                "out": json.dumps(self._pages(self.statuses.get(sha, [])))
            }
        summary_keys = ("id", "name", "target", "source_type", "source", "enforcement", "node_id")
        summaries = [{key: ruleset[key] for key in summary_keys} for ruleset in self.rulesets]
        out[self.listing(self.path("ruleset"))] = {"out": json.dumps(self._pages(summaries))}
        for ruleset in self.rulesets:
            detail = f"api repos/{REPO}/rulesets/{ruleset['id']}?includes_parents=true"
            out[detail] = {"out": json.dumps(ruleset)}
        branches = [{"name": name, "protected": True} for name in self.protections]
        out[self.listing(self.path("branch-protection"))] = {
            "out": json.dumps(self._pages(branches))
        }
        for name, protection in self.protections.items():
            out[f"api repos/{REPO}/branches/{quote(name, safe='')}/protection"] = {
                "out": json.dumps(protection)
            }
        return out


class Ticks:
    """A clock that moves one second per reading, from a fixed moment."""

    def __init__(self, start: str = "2026-09-10T00:00:00Z") -> None:
        self.now = ForgeSnapshot.moment(start)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


@pytest.fixture
def snap(tmp_path: Path) -> Path:
    """The snapshot directory: beside `fake_gh`'s `bin/`, never the same directory."""
    return tmp_path / "snap"


def snapshot(out: Path, *, per_page: int = 100, clock: Ticks | None = None) -> ForgeSnapshot:
    reader = GithubForgeReader(GhTransport(), REPO, per_page=per_page)
    store = JsonlSnapshotStore(out, forge=reader.forge, repository=reader.repository)
    return ForgeSnapshot(reader, store, clock=clock or Ticks())


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def verify(path: Path) -> str | None:
    """Recompute a class file's chain from its bytes alone; return the head, or raise."""
    head: str | None = None
    for number, raw in enumerate(path.read_bytes().splitlines(), start=1):
        record = json.loads(raw)
        sealed = record.pop("sha256")
        body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        # The bytes on disk ARE the canonical form, so the body re-serialises to them.
        rendered = json.dumps({**record, "sha256": sealed}, sort_keys=True, separators=(",", ":"))
        assert rendered.encode() == raw, f"line {number} is not in canonical form"
        assert hashlib.sha256(body).hexdigest() == sealed, f"line {number} does not match its seal"
        content = json.dumps(record["payload"], sort_keys=True, separators=(",", ":")).encode()
        assert hashlib.sha256(content).hexdigest() == record["payload_sha256"]
        assert record["prev"] == head, f"line {number} does not link to the line before it"
        head = sealed
    return head


# -- a full capture ------------------------------------------------------------------------


def test_a_full_capture_writes_every_class_verbatim_and_chained(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    manifest = snapshot(snap).capture()

    assert (
        manifest["schema"] == ForgeSnapshot.MANIFEST_SCHEMA
        and manifest["record_schema"] == ForgeSnapshot.RECORD_SCHEMA
    )
    assert (manifest["forge"], manifest["repository"]) == ("github", REPO)
    assert manifest["complete"] is True and manifest["since"] is None
    expected = {
        "issue": world.issues,
        "comment": world.comments,
        "change-request": world.pulls,
        "review": world.reviews[2],
        "review-comment": world.review_comments,
        "label": world.labels,
        "milestone": world.milestones,
        "release": world.releases,
        "tag": world.tags,
        "repository-metadata": [world.repository],
        "commit-comment": world.commit_comments,
        "check-run": world.check_runs["a" * 40],
        "commit-status": world.statuses["a" * 40],
        "ruleset": world.rulesets,
    }
    for name, items in expected.items():
        spec = ForgeClass.named(name)
        records = lines(snap / f"{name}.jsonl")
        # Verbatim: the payload is the forge's JSON, every field, unicode and all.
        assert [r["payload"] for r in records] == sorted(
            items, key=lambda i: str(i.get("updated_at", ""))
        ) or [r["payload"] for r in records] == items
        assert {r["native_id"] for r in records} == {str(i[spec.id_field]) for i in items}
        assert all(r["class"] == name and r["native_class"] == spec.native_class for r in records)
        entry = manifest["classes"][name]
        assert entry["status"] == "captured" and entry["problem"] == ""
        assert entry["observed"] == entry["appended"] == entry["records"] == len(items)
        assert entry["head"] == verify(snap / f"{name}.jsonl")
    # The issue side of a pull request is kept, and says what it is.
    assert any("pull_request" in r["payload"] for r in lines(snap / "issue.jsonl"))
    # Tags have no numeric id; their name is theirs.
    assert lines(snap / "tag.jsonl")[0]["native_id"] == "v1.0.0"
    # The asset manifest rides inside the release, verbatim.
    assert lines(snap / "release.jsonl")[0]["payload"]["assets"][0]["size"] == 20480
    # The forge's latest update is 2026-09-02; the capture began at 2026-09-10T00:00:01Z by
    # this machine's clock. Nothing can have been missed up to five minutes before that.
    cursors = {n: e["cursor"] for n, e in manifest["classes"].items()}
    floor = "2026-09-09T23:55:01Z"
    assert cursors == {
        "issue": floor,
        "comment": floor,
        "change-request": floor,
        "review": floor,
        "review-comment": floor,
        "label": None,
        "milestone": None,
        "release": None,
        "tag": None,
        "repository-metadata": None,
        "commit-comment": None,
        "check-run": floor,
        "commit-status": floor,
        "timeline-event": floor,
        "traffic": None,
        "workflow-run": floor,
        "ruleset": None,
        "branch-protection": None,
    }
    assert manifest["resume_since"] == floor
    assert manifest["clock_skew_seconds"] == 300
    assert json.loads((snap / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8")) == manifest
    assert not (snap / f"{ForgeSnapshot.MANIFEST_NAME}.partial").exists()
    # Read-only: every call a capture made is a GET listing, nothing else.
    assert all(call.startswith("api repos/acme/widgets") for call in fake_gh.calls())
    assert not any("--method" in call or " -f " in call for call in fake_gh.calls())


def test_a_capture_repeated_over_the_same_moment_appends_nothing(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    first = snapshot(snap).capture()
    before = {name: (snap / f"{name}.jsonl").read_bytes() for name in NAMES}
    second = snapshot(snap).capture()
    for name in NAMES:
        assert (snap / f"{name}.jsonl").read_bytes() == before[name]
        entry = second["classes"][name]
        assert entry["appended"] == 0 and entry["unchanged"] == entry["observed"]
        assert entry["head"] == first["classes"][name]["head"]


# -- the chain -----------------------------------------------------------------------------


def test_the_chain_exposes_an_edited_a_removed_and_a_reordered_line(fake_gh, snap):
    world = World.seeded()
    world.labels.append({**world.labels[0], "id": 103, "name": "third"})
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["label"])
    path = snap / "label.jsonl"
    original = path.read_bytes().splitlines(keepends=True)
    assert len(original) == 3 and verify(path)

    edited = json.loads(original[1])
    edited["payload"]["name"] = "forged"
    tampered = json.dumps(edited, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    for broken in (
        [original[0], tampered, original[2]],  # a line's content changed
        [original[0], original[2]],  # a line removed
        [original[1], original[0], original[2]],  # two lines swapped
    ):
        path.write_bytes(b"".join(broken))
        with pytest.raises(AssertionError):
            verify(path)


@pytest.mark.parametrize("tamper", ("canonical", "record", "payload", "previous"))
def test_the_store_refuses_a_tampered_chain_before_reading_the_forge(fake_gh, snap, tamper):
    world = World.seeded()
    world.labels.append({**world.labels[0], "id": 103, "name": "third"})
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["label"])
    path = snap / "label.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    if tamper == "canonical":
        raw_lines = path.read_bytes().splitlines(keepends=True)
        raw_lines[1] = raw_lines[1].removesuffix(b"\n") + b" \n"
        path.write_bytes(b"".join(raw_lines))
    else:
        record = records[1]
        if tamper == "record":
            record["sha256"] = "0" * 64
        elif tamper == "payload":
            record["payload"]["name"] = "forged"
            record.pop("sha256")
            record["sha256"] = ForgeSnapshot.digest(record)
        else:
            record["prev"] = "0" * 64
            record.pop("sha256")
            record["sha256"] = ForgeSnapshot.digest(record)
        records[1] = record
        path.write_bytes(b"".join(ForgeSnapshot.canonical_bytes(item) + b"\n" for item in records))

    fake_gh.forget()
    with pytest.raises(SnapshotStoreError, match=r"label\.jsonl line 2"):
        JsonlSnapshotStore(snap, forge="github", repository=REPO).chain("label")
    assert fake_gh.calls() == []


def test_the_canonical_form_is_the_ledgers_and_stable():
    record = {"b": [1, {"z": None, "a": "é✨"}], "a": True}
    assert (
        ForgeSnapshot.canonical_bytes(record)
        == b'{"a":true,"b":[1,{"a":"\\u00e9\\u2728","z":null}]}'
    )
    assert ForgeSnapshot.canonical_bytes(record) == ForgeSnapshot.canonical_bytes(
        dict(reversed(list(record.items())))
    )
    # A golden value: if this moves, every record ever sealed stops verifying.
    assert (
        ForgeSnapshot.digest(record)
        == hashlib.sha256(ForgeSnapshot.canonical_bytes(record)).hexdigest()
    )
    assert (
        ForgeSnapshot.digest(record)
        == "db6424cb96e5f75d4faa72e153d8858e8c3417163a7d6430b400391814635a2f"
    )


def test_the_canonical_form_matches_vibeys_ledger_byte_for_byte():
    ledger = pytest.importorskip("vibey.domain.engine.services.ledger").Ledger
    for value in ({"b": 1, "a": [None, "é", 2.5]}, {"payload": {"✨": {"x": [True]}}}, {}):
        assert ForgeSnapshot.canonical_bytes(value) == ledger.canonical_bytes(value)
        assert ForgeSnapshot.digest(value) == ledger.digest_event(value)


def test_moments_are_written_the_way_github_writes_them():
    assert ForgeSnapshot.stamp(ForgeSnapshot.moment("2026-09-18")) == "2026-09-18T00:00:00Z"
    assert (
        ForgeSnapshot.stamp(ForgeSnapshot.moment("2026-09-18T12:30:45.9+02:00"))
        == "2026-09-18T10:30:45Z"
    )
    assert ForgeSnapshot.stamp(datetime(2026, 9, 18, tzinfo=UTC)) == "2026-09-18T00:00:00Z"
    with pytest.raises(ValueError):
        ForgeSnapshot.moment("yesterday")


# -- could not look ------------------------------------------------------------------------


def test_a_class_that_could_not_be_looked_at_is_recorded_never_written_as_empty(fake_gh, snap):
    world = World.seeded()
    world.milestones = []
    answers = world.answers()
    answers[World.listing(world.path("comment"))] = {"err": "HTTP 502: Bad Gateway\n", "code": 1}
    answers[World.listing(world.path("label"))] = {"out": "<html>not json</html>"}
    answers[World.listing(world.path("tag"))] = {"out": json.dumps({"message": "Not Found"})}
    answers[World.listing(world.path("release"))] = {"out": json.dumps([[1, 2]])}
    fake_gh.script(answers)
    manifest = snapshot(snap).capture()

    assert manifest["complete"] is False
    problems = {n: e["problem"] for n, e in manifest["classes"].items() if e["problem"]}
    assert problems == {
        "comment": f"`gh api {world.path('comment')}` failed: HTTP 502: Bad Gateway",
        "label": f"`gh api {world.path('label')}` returned output that is not JSON",
        "tag": f"`api {world.path('tag')}` did not answer with a list of pages",
        "release": f"`api {world.path('release')}` listed something that is not a JSON object",
    }
    for name in problems:
        entry = manifest["classes"][name]
        assert entry["status"] == "could-not-look"
        assert entry["observed"] is None and entry["appended"] == 0 and entry["cursor"] is None
        assert not (snap / f"{name}.jsonl").exists()
    # Looked, and found nothing, is a different fact, and reads as one.
    empty = manifest["classes"]["milestone"]
    assert (empty["status"], empty["observed"], empty["records"]) == ("captured", 0, 0)
    assert not (snap / "milestone.jsonl").exists()
    # A resumable class that could not look holds the resume point back.
    assert manifest["resume_since"] is None
    assert manifest["classes"]["issue"]["status"] == "captured"


def test_a_missing_client_is_a_class_it_could_not_look_at(tmp_path):
    reader = GithubForgeReader(GhTransport(executable="gh-is-not-installed-here"), REPO)
    store = JsonlSnapshotStore(tmp_path, forge=reader.forge, repository=REPO)
    manifest = ForgeSnapshot(reader, store, clock=Ticks()).capture(classes=["issue", "review"])
    assert manifest["complete"] is False
    assert manifest["classes"]["issue"]["problem"] == (
        "the GitHub CLI (`gh-is-not-installed-here`) is not installed"
    )
    assert manifest["classes"]["review"]["problem"] == (
        "the change requests these reviews belong to could not be listed:"
        " the GitHub CLI (`gh-is-not-installed-here`) is not installed"
    )
    assert sorted(p.name for p in tmp_path.iterdir()) == [ForgeSnapshot.MANIFEST_NAME]


def test_a_review_listing_that_fails_holds_back_only_the_reviews(fake_gh, snap):
    world = World.seeded()
    answers = world.answers()
    answers[World.listing(world.path("review", number=2))] = {"err": "HTTP 403\n", "code": 1}
    fake_gh.script(answers)
    manifest = snapshot(snap).capture(classes=["change-request", "review"])
    assert manifest["classes"]["change-request"]["status"] == "captured"
    assert manifest["classes"]["review"]["status"] == "could-not-look"
    assert manifest["classes"]["review"]["problem"].endswith("failed: HTTP 403")
    assert not (snap / "review.jsonl").exists()
    # One walk of the change requests served both classes.
    assert sum(call.startswith("api repos/acme/widgets/pulls?") for call in fake_gh.calls()) == 1


def test_a_change_request_page_that_fails_or_is_malformed_is_reported(fake_gh, snap):
    world = World.seeded()
    answers = world.answers()
    answers[world.page(1)] = {"err": "HTTP 500\n", "code": 1}
    fake_gh.script(answers)
    failed = snapshot(snap / "a").capture(classes=["change-request"])
    assert failed["classes"]["change-request"]["problem"].endswith("failed: HTTP 500")

    answers[world.page(1)] = {"out": json.dumps({"message": "Moved"})}
    fake_gh.script(answers)
    shaped = snapshot(snap / "b").capture(classes=["change-request"])
    assert shaped["classes"]["change-request"]["problem"] == (
        f"`api {world.page(1)[4:]}` did not answer with a list of JSON objects"
    )


def test_items_the_forge_cannot_identify_are_refused_not_guessed(fake_gh, snap):
    world = World.seeded()
    world.labels.append({"name": "no-id"})
    world.tags.append({"name": True})
    world.pulls.append(
        {**world.pulls[0], "id": 2003, "number": None, "updated_at": "2026-09-01T00:00:00Z"}
    )
    fake_gh.script(world.answers())
    manifest = snapshot(snap).capture(classes=["label", "tag", "review"])
    assert manifest["classes"]["label"]["problem"] == "the forge listed a label with no `id`"
    assert manifest["classes"]["tag"]["problem"] == "the forge listed a tag with no `name`"
    assert manifest["classes"]["review"]["problem"] == (
        "change request 2003 has no number to list its reviews by"
    )


# -- resuming ------------------------------------------------------------------------------


def test_a_capture_resumes_from_its_cursor_and_continues_every_chain(fake_gh, snap):
    world = World.seeded()
    # One comment edited inside the clock-skew allowance: its update time is the forge's
    # latest, so it, and not the machine's clock, sets the comment cursor.
    world.comments.append({**world.comments[0], "id": 5003, "updated_at": "2026-09-09T23:58:00Z"})
    fake_gh.script(world.answers())
    first = snapshot(snap).capture()
    heads = {name: first["classes"][name]["head"] for name in NAMES}
    assert first["classes"]["comment"]["cursor"] == "2026-09-09T23:58:00Z"
    resume = first["resume_since"]
    assert resume == "2026-09-09T23:55:01Z"

    # A day on the forge: an issue edited, a comment added, the pull request reviewed again
    # (which updates it), a label renamed. Everything else is exactly as it was.
    world.issues[0] = {
        **world.issues[0],
        "title": "Crash on start (macOS)",
        "updated_at": "2026-09-10T10:00:00Z",
    }
    world.comments.append(
        {
            **world.comments[0],
            "id": 5002,
            "body": "Fixed for me.",
            "created_at": "2026-09-10T11:00:00Z",
            "updated_at": "2026-09-10T11:00:00Z",
        }
    )
    world.pulls[0] = {**world.pulls[0], "updated_at": "2026-09-10T12:00:00Z"}
    world.reviews[2].append(
        {
            **world.reviews[2][0],
            "id": 7002,
            "body": "Post-merge: +1",
            "state": "COMMENTED",
            "submitted_at": "2026-09-10T12:00:00Z",
        }
    )
    world.labels[1] = {**world.labels[1], "name": "documentation"}
    fake_gh.script(world.answers(resume))
    fake_gh.forget()
    second = snapshot(snap, clock=Ticks("2026-09-11T00:00:00Z")).capture(since="resume")

    assert second["since"] == resume and second["complete"] is True
    # The since-filtered endpoints were asked from the cursor, not from the beginning.
    calls = fake_gh.calls()
    for name in ("issue", "comment", "review-comment"):
        assert World.listing(world.path(name, resume)) in calls
    observed = {
        n: (e["observed"], e["appended"], e["unchanged"]) for n, e in second["classes"].items()
    }
    assert observed == {
        "issue": (1, 1, 0),
        "comment": (2, 1, 1),  # the new comment, and the one inside the overlap, unchanged
        "change-request": (1, 1, 0),
        "review": (2, 1, 1),  # the change request's new review, and its old one unchanged
        "review-comment": (0, 0, 0),
        "label": (2, 1, 1),
        "milestone": (1, 0, 1),
        "release": (1, 0, 1),
        "tag": (1, 0, 1),
        "repository-metadata": (1, 0, 1),
        "commit-comment": (1, 0, 1),
        "check-run": (1, 0, 1),
        "commit-status": (1, 0, 1),
        "timeline-event": (1, 0, 1),  # only the updated issue's timeline is walked
        "traffic": (4, 0, 4),
        "workflow-run": (0, 0, 0),  # the seeded run predates the resume point
        "ruleset": (1, 0, 1),
        "branch-protection": (1, 0, 1),
    }
    for name in NAMES:
        records = lines(snap / f"{name}.jsonl")
        appended = second["classes"][name]["appended"]
        if appended:
            # The first record this capture wrote links to the last one the previous wrote.
            assert records[-appended]["prev"] == heads[name]
        assert verify(snap / f"{name}.jsonl") == second["classes"][name]["head"]
    # Point in time: both versions of the edited issue are there, each with its moment.
    versions = [r for r in lines(snap / "issue.jsonl") if r["native_id"] == "1001"]
    assert [v["payload"]["title"] for v in versions] == ["Crash on start", "Crash on start (macOS)"]
    assert versions[0]["captured_at"] < versions[1]["captured_at"]
    assert second["resume_since"] == "2026-09-10T23:55:01Z"


def test_the_change_request_walk_stops_at_the_cursor(fake_gh, snap):
    world = World.seeded(per_page=2)
    template = world.pulls[0]
    world.pulls = [
        {**template, "id": 2100 + n, "number": 100 + n, "updated_at": f"2026-09-0{n}T00:00:00Z"}
        for n in range(1, 7)
    ]
    fake_gh.script(world.answers())
    manifest = snapshot(snap, per_page=2).capture(
        classes=["change-request"], since="2026-09-04T00:00:00Z"
    )
    entry = manifest["classes"]["change-request"]
    # Three observed; and no cursor, because everything before the moment was never walked.
    assert (entry["observed"], entry["cursor"]) == (3, None)
    assert [c for c in fake_gh.calls() if "pulls?" in c] == [world.page(1), world.page(2)]
    ids = [r["native_id"] for r in lines(snap / "change-request.jsonl")]
    assert ids == ["2106", "2105", "2104"]

    fake_gh.forget()
    full = snapshot(snap / "full", per_page=2).capture(classes=["change-request"])
    assert full["classes"]["change-request"]["observed"] == 6
    assert [c for c in fake_gh.calls() if "pulls?" in c] == [world.page(n) for n in (1, 2, 3, 4)]


def test_a_capture_from_past_the_cursor_leaves_the_gap_for_resume_to_fill(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers(None, "2026-09-20T00:00:00Z", "2026-09-01T00:00:00Z"))
    first = snapshot(snap).capture(classes=["issue"])
    assert first["classes"]["issue"]["cursor"] == "2026-09-09T23:55:01Z"
    # Asked to start ten days AFTER the cursor, the capture leaves those ten days unwalked,
    # so the cursor does not move, however late this machine's clock says it is.
    later = snapshot(snap, clock=Ticks("2026-09-30T00:00:00Z")).capture(
        classes=["issue"], since="2026-09-20T00:00:00Z"
    )
    assert later["classes"]["issue"]["cursor"] == "2026-09-09T23:55:01Z"
    # From before the cursor, the walk overlaps what was seen, and the cursor moves on.
    earlier = snapshot(snap, clock=Ticks("2026-09-30T00:00:00Z")).capture(
        classes=["issue"], since="2026-09-01T00:00:00Z"
    )
    assert earlier["classes"]["issue"]["cursor"] == "2026-09-29T23:55:01Z"


def test_an_empty_class_does_not_hold_every_resume_point_back(fake_gh, snap):
    world = World.seeded()
    world.pulls, world.reviews, world.review_comments = [], {}, []
    fake_gh.script(world.answers())
    manifest = snapshot(snap).capture()
    for name in ("change-request", "review", "review-comment"):
        entry = manifest["classes"][name]
        assert (entry["observed"], entry["cursor"]) == (0, "2026-09-09T23:55:01Z")
    assert manifest["resume_since"] == "2026-09-09T23:55:01Z"


def test_update_times_the_forge_did_not_give_do_not_move_a_cursor(fake_gh, snap):
    world = World.seeded()
    world.pulls = [
        {**world.pulls[0], "id": 2201, "number": 21, "updated_at": None},
        {**world.pulls[0], "id": 2202, "number": 22, "updated_at": "not a moment"},
    ]
    fake_gh.script(world.answers())
    after = snapshot(snap / "a").capture(classes=["change-request"], since="2026-09-09T00:00:00Z")
    # Kept, because nothing says they are older than the moment.
    assert after["classes"]["change-request"]["observed"] == 2
    full = snapshot(snap / "b", clock=Ticks("2026-09-10T00:00:00Z")).capture(
        classes=["change-request"]
    )
    # And no cursor is read out of them: only the clock's floor stands.
    assert full["classes"]["change-request"]["cursor"] == "2026-09-09T23:55:01Z"


def test_resume_with_no_resume_point_is_a_full_capture(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    manifest = snapshot(snap).capture(classes=["label"], since="resume")
    assert manifest["since"] is None and manifest["resume_since"] is None
    again = snapshot(snap).capture(classes=["label"], since="resume")
    assert again["since"] is None


def test_classes_not_selected_are_named_and_keep_their_cursors(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    first = snapshot(snap).capture()
    second = snapshot(snap).capture(classes=["label"])
    for name in NAMES:
        entry, before = second["classes"][name], first["classes"][name]
        if name == "label":
            continue
        assert entry["status"] == "not-selected" and entry["captured_at"] is None
        assert (entry["records"], entry["head"], entry["cursor"]) == (
            before["records"],
            before["head"],
            before["cursor"],
        )
    not_selected = [e["class"] for e in second["excluded"] if e["class"] in NAMES]
    assert sorted(not_selected) == sorted(set(NAMES) - {"label"})
    assert second["resume_since"] == first["resume_since"]


def test_a_hand_edited_manifest_cannot_supply_a_cursor(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["label"])
    path = snap / ForgeSnapshot.MANIFEST_NAME
    for classes in (
        [],
        {"issue": "x"},
        {"issue": {"cursor": 7}},
        {"issue": {"cursor": "someday"}},
    ):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["classes"] = classes
        path.write_text(json.dumps(manifest), encoding="utf-8")
        again = snapshot(snap).capture(classes=["label"])
        assert again["classes"]["issue"]["cursor"] is None


# -- refusals ------------------------------------------------------------------------------


def test_selections_and_moments_are_checked_before_anything_is_read(fake_gh, snap):
    capture = snapshot(snap)
    with pytest.raises(ValueError, match="unknown artifact class 'pr'; supported: issue"):
        capture.capture(classes=["pr"])
    with pytest.raises(ValueError, match="no artifact class selected"):
        capture.capture(classes=[])
    with pytest.raises(ValueError, match="not an ISO 8601 moment: 'last week'"):
        capture.capture(since="last week")
    with pytest.raises(ValueError, match="unknown artifact class"):
        GithubForgeReader(GhTransport(), REPO).read("wiki", None)
    assert fake_gh.calls() == [] and not snap.exists()


def test_a_negative_clock_allowance_is_refused(tmp_path):
    reader = GithubForgeReader(GhTransport(), REPO)
    store = JsonlSnapshotStore(tmp_path, forge="github", repository=REPO)
    with pytest.raises(ValueError, match="clock_skew must not be negative"):
        ForgeSnapshot(reader, store, clock_skew=timedelta(seconds=-1))


def test_a_resume_point_that_is_not_a_moment_is_refused(tmp_path):
    (tmp_path / ForgeSnapshot.MANIFEST_NAME).write_text(
        json.dumps(
            {
                "schema": ForgeSnapshot.MANIFEST_SCHEMA,
                "forge": "github",
                "repository": REPO,
                "resume_since": "resume",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="not an ISO 8601 moment: 'resume'"):
        snapshot(tmp_path).capture(since="resume")


@pytest.mark.parametrize(
    ("repository", "per_page", "message"),
    [
        ("widgets", 100, "not an owner/name repository"),
        ("acme/widgets/../../x", 100, "not an owner/name repository"),
        (REPO, 0, "per_page must be between 1 and 100"),
        (REPO, 101, "per_page must be between 1 and 100"),
    ],
)
def test_the_reader_refuses_what_it_cannot_ask_about(repository, per_page, message):
    with pytest.raises(ValueError, match=message):
        GithubForgeReader(GhTransport(), repository, per_page=per_page)


def foreign(**overrides: Any) -> bytes:
    """A line that is almost this store's own label record, but for `overrides`."""
    record = {
        "schema": ForgeSnapshot.RECORD_SCHEMA,
        "forge": "github",
        "repository": REPO,
        "class": "label",
        "native_class": "label",
        "native_id": "1",
        "payload_sha256": "x",
        "sha256": "y",
    }
    return json.dumps({**record, **overrides}).encode() + b"\n"


@pytest.mark.parametrize(
    "line",
    [
        b"{not json\n",
        b'{"schema":"vibey.forge-record/1","forge":"github"',  # torn: the write never finished
        b"\xff\xfe\n",  # not UTF-8
        b"[]\n",
        foreign(schema="vibey.forge-record/2"),  # a schema this store does not write
        foreign(repository="other/repo"),  # another repository's chain
        foreign(native_id=1),  # an id that is not a string
    ],
)
def test_a_class_file_this_store_did_not_write_is_refused_whole(fake_gh, snap, line):
    fake_gh.script(World.seeded().answers())
    snapshot(snap).capture(classes=["label"])
    path = snap / "label.jsonl"
    path.write_bytes(path.read_bytes() + line)
    before = {p.name: p.read_bytes() for p in snap.iterdir()}
    fake_gh.forget()
    with pytest.raises(SnapshotStoreError, match=r"label.jsonl line 3 is not a vibey"):
        snapshot(snap).capture(classes=["issue"])
    # Refused before the forge was asked anything, and nothing was written.
    assert fake_gh.calls() == []
    assert {p.name: p.read_bytes() for p in snap.iterdir()} == before


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{nope", "is not JSON"),
        ("[]", "is not a vibey.forge-manifest/1 manifest"),
        (json.dumps({"schema": "other"}), "is not a vibey.forge-manifest/1 manifest"),
        (
            json.dumps(
                {
                    "schema": ForgeSnapshot.MANIFEST_SCHEMA,
                    "forge": "github",
                    "repository": "else/where",
                }
            ),
            "describes github else/where, not github acme/widgets",
        ),
    ],
)
def test_a_manifest_for_something_else_is_refused(tmp_path, text, message):
    (tmp_path / ForgeSnapshot.MANIFEST_NAME).write_text(text, encoding="utf-8")
    with pytest.raises(SnapshotStoreError, match=message):
        snapshot(tmp_path).capture()


# -- exclusion honesty ---------------------------------------------------------------------


def test_every_class_the_issue_names_is_captured_or_excluded_with_a_reason():
    captured = {spec.name for spec in ForgeSnapshot.classes()}
    excluded = [name for name, _reason in ForgeSnapshot.EXCLUDED]
    assert len(excluded) == len(set(excluded)), "an excluded class is named twice"
    assert not captured & set(excluded), "a class is both captured and excluded"
    assert all(reason.strip() and reason.endswith(".") for _name, reason in ForgeSnapshot.EXCLUDED)
    # vibey#136's own enumeration, in its words, mapped to the names used here.
    named_by_the_issue = {
        "issues": "issue",
        "issue comments": "comment",
        "PR comments": "review-comment",
        "reviews": "review",
        "review threads": "review-thread",
        "timeline events": "timeline-event",
        "labels": "label",
        "milestones": "milestone",
        "releases": "release",
        "asset manifests": "release",
        "check runs": "check-run",
        "statuses": "commit-status",
        "discussions": "discussion",
        "rulesets": "ruleset",
        "branch protections": "branch-protection",
        "repository metadata": "repository-metadata",
        "workflow-run records": "workflow-run",
        "pull requests": "change-request",
        "tags": "tag",
    }
    missing = {k: v for k, v in named_by_the_issue.items() if v not in captured | set(excluded)}
    assert not missing, f"silently dropped: {missing}"


def test_the_manifest_names_every_exclusion_and_every_class_left_out(fake_gh, snap):
    fake_gh.script(World.seeded().answers())
    manifest = snapshot(snap).capture(classes=["tag"])
    listed = [(e["class"], e["reason"]) for e in manifest["excluded"]]
    assert listed[: len(ForgeSnapshot.EXCLUDED)] == list(ForgeSnapshot.EXCLUDED)
    left_out = listed[len(ForgeSnapshot.EXCLUDED) :]
    assert [name for name, _ in left_out] == [n for n in NAMES if n != "tag"]
    assert all("not selected" in reason for _, reason in left_out)
    assert set(manifest["classes"]) == set(NAMES)


def test_exclusions_are_a_parameter_not_a_constant(fake_gh, snap):
    fake_gh.script(World.seeded().answers())
    reader = GithubForgeReader(GhTransport(), REPO)
    store = JsonlSnapshotStore(snap, forge="github", repository=REPO)
    extra = (("discussion", "Read by another tool."),)
    manifest = ForgeSnapshot(reader, store, clock=Ticks(), excluded=extra).capture(classes=["tag"])
    assert manifest["excluded"][0] == {"class": "discussion", "reason": "Read by another tool."}


# -- seams ---------------------------------------------------------------------------------


def test_each_class_honours_its_declared_seam(tmp_path):
    reader = GithubForgeReader(GhTransport(), REPO)
    store = JsonlSnapshotStore(tmp_path, forge="github", repository=REPO)
    assert isinstance(reader, ForgeReaderInterface)
    assert isinstance(store, SnapshotStoreInterface)
    assert isinstance(ForgeSnapshot(reader, store), ForgeSnapshotInterface)
    assert store.chain("label") == ChainHead(0, None)
    assert store.path("label") == tmp_path / "label.jsonl"


class ScriptedReader:
    """A reader that is not GitHub: the snapshot drives any forge through the seam."""

    forge = "forgejo"
    repository = REPO

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        spec = ForgeClass.named(forge_class)
        payload: Mapping[str, Any] = {"id": 1, "seen": since}
        return ForgeRead(spec.name, spec.native_class, (("1", payload),), None)


def test_the_snapshot_depends_on_the_reader_seam_not_on_github(tmp_path):
    store = JsonlSnapshotStore(tmp_path, forge="forgejo", repository=REPO)
    manifest = ForgeSnapshot(ScriptedReader(), store).capture(classes=["label"])
    assert manifest["forge"] == "forgejo" and manifest["classes"]["label"]["appended"] == 1
    record = lines(tmp_path / "label.jsonl")[0]
    assert record["forge"] == "forgejo" and record["captured_at"].endswith("Z")


# -- the command ---------------------------------------------------------------------------


def test_the_command_captures_reports_and_exits_zero(fake_gh, snap, capsys):
    fake_gh.script(World.seeded().answers())
    out = snap / "snap"
    assert Cli.main(["forge-snapshot", "--out", str(out), "--repo", REPO]) == 0
    printed = capsys.readouterr()
    assert f"vibey-gh forge-snapshot: github {REPO} into {out}" in printed.out
    assert "  issue: 2 observed, 2 appended, 0 unchanged; 2 record(s), head " in printed.out
    assert "  milestone: 1 observed" in printed.out
    assert f"{len(ForgeSnapshot.EXCLUDED)} artifact class(es) not captured" in printed.out
    assert "resume with --since 20" in printed.out and "(or --since resume)" in printed.out
    assert printed.err == ""


def test_the_command_exits_one_and_names_what_it_could_not_look_at(fake_gh, snap, capsys):
    world = World.seeded()
    world.milestones = []
    answers = world.answers()
    answers[World.listing(world.path("label"))] = {"err": "HTTP 401: Bad credentials\n", "code": 1}
    fake_gh.script(answers)
    code = Cli.main(
        [
            "forge-snapshot",
            "--out",
            str(snap),
            "--repo",
            REPO,
            "--classes",
            "label, milestone ,tag",
            "--since",
            "resume",
        ]
    )
    printed = capsys.readouterr()
    assert code == 1
    assert (
        "  label: COULD NOT LOOK, nothing written: `gh api repos/acme/widgets/labels" in printed.err
    )
    assert "  milestone: 0 observed, 0 appended, 0 unchanged; 0 record(s), head none" in printed.out
    assert "  issue: not selected" in printed.out
    assert "no resume point was recorded, so this capture is a full one" in printed.out
    assert "resume with" not in printed.out


def test_the_command_reads_the_repository_the_way_every_other_command_does(
    fake_gh, snap, monkeypatch, capsys
):
    fake_gh.script(World.seeded().answers())
    monkeypatch.setenv("GH_REPO", REPO)
    assert Cli.main(["forge-snapshot", "--out", str(snap), "--classes", "tag"]) == 0
    assert f"github {REPO} into" in capsys.readouterr().out

    monkeypatch.delenv("GH_REPO")
    fake_gh.script({"repo view --json nameWithOwner": {"err": "not a git repository\n", "code": 1}})
    assert Cli.main(["forge-snapshot", "--out", str(snap), "--classes", "tag"]) == 1
    assert "could not tell which repository to read: gh repo view" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--classes", "pr"], "unknown artifact class 'pr'"),
        (["--classes", " , "], "no artifact class selected"),
        (["--since", "tomorrow-ish"], "not an ISO 8601 moment"),
        (["--per-page", "500"], "per_page must be between 1 and 100"),
        (["--clock-skew", "-5"], "clock_skew must not be negative"),
    ],
)
def test_the_command_exits_two_for_arguments_that_name_no_capture(
    fake_gh, snap, capsys, argv, message
):
    code = Cli.main(["forge-snapshot", "--out", str(snap), "--repo", REPO, *argv])
    assert code == 2 and message in capsys.readouterr().err
    assert fake_gh.calls() == []


def test_the_command_exits_one_on_a_snapshot_it_cannot_extend(fake_gh, snap, capsys):
    snap.mkdir()
    (snap / ForgeSnapshot.MANIFEST_NAME).write_text("{", encoding="utf-8")
    assert Cli.main(["forge-snapshot", "--out", str(snap), "--repo", REPO]) == 1
    assert "manifest.json is not JSON" in capsys.readouterr().err
    assert fake_gh.calls() == []


def test_the_repository_read_is_the_shared_one(monkeypatch):
    # The command resolves `owner/name` through `github_state.repository`, the one resolver
    # every other command uses, rather than growing an eighth.
    monkeypatch.setenv("GH_REPO", "someone/else")
    assert GithubState.repository() == "someone/else"


def test_the_schema_document_names_every_class_and_every_exclusion():
    """`docs/forge-snapshot.md` is the reference a reader has; it may not drift from the code."""
    text = (Path(__file__).resolve().parents[3] / "docs" / "gh" / "forge-snapshot.md").read_text(
        encoding="utf-8"
    )
    for spec in ForgeSnapshot.classes():
        assert f"| `{spec.name}.jsonl` | `{spec.name}` | `{spec.native_class}` |" in text
    for name, _reason in ForgeSnapshot.EXCLUDED:
        assert f"| `{name}` |" in text, f"docs/forge-snapshot.md does not name `{name}`"
    for schema in (ForgeSnapshot.RECORD_SCHEMA, ForgeSnapshot.MANIFEST_SCHEMA):
        assert f"`{schema}`" in text
    # The envelope is one list on every forge (#1572); the document names each of its fields.
    for field_name in ForgeSnapshot.ENVELOPE_FIELDS:
        assert f"| `{field_name}` |" in text, f"docs/forge-snapshot.md does not name `{field_name}`"


# -- --verify: a walk over a whole snapshot, reading nothing from the forge (#1570) -----------


def resealed(record: dict[str, Any]) -> dict[str, Any]:
    record.pop("sha256", None)
    record["sha256"] = ForgeSnapshot.digest(record)
    return record


def write_lines(path: Path, records: list[dict[str, Any]]) -> None:
    path.write_bytes(b"".join(ForgeSnapshot.canonical_bytes(item) + b"\n" for item in records))


@pytest.fixture
def captured(fake_gh, snap) -> Path:
    """A full snapshot in which every class file holds at least three chained records."""
    fake_gh.script(World.seeded().answers())
    snapshot(snap).capture()
    manifest = json.loads((snap / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8"))
    for name in NAMES:
        path = snap / f"{name}.jsonl"
        records = lines(path) if path.is_file() else []
        while len(records) < 3:
            template = records[-1] if records else None
            if template is None:
                template = {
                    "schema": ForgeSnapshot.RECORD_SCHEMA,
                    "forge": "github",
                    "repository": REPO,
                    "class": name,
                    "native_class": name,
                    "captured_at": "2026-01-01T00:00:00Z",
                    "payload": {"id": 0},
                    "payload_sha256": ForgeSnapshot.digest({"id": 0}),
                    "prev": None,
                }
            payload = {"id": len(records) + 1000}
            records.append(
                resealed(
                    {
                        **template,
                        "native_id": str(len(records) + 1000),
                        "payload": payload,
                        "payload_sha256": ForgeSnapshot.digest(payload),
                        "prev": records[-1]["sha256"] if records else None,
                    }
                )
            )
        write_lines(path, records)
        manifest["classes"][name]["records"] = len(records)
        manifest["classes"][name]["head"] = records[-1]["sha256"]
    (snap / ForgeSnapshot.MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return snap


def broken(root: Path) -> dict[str, BreakModel]:
    found = SnapshotVerifier(root).verify()
    return {item.forge_class: item for item in found}


def test_an_intact_snapshot_verifies_with_no_forge_and_exits_zero(captured, fake_gh, capsys):
    fake_gh.forget()
    assert SnapshotVerifier(captured).verify() == ()
    assert isinstance(SnapshotVerifier(captured), SnapshotVerifierInterface)
    assert Cli.main(["forge-snapshot", "--verify", str(captured)]) == 0
    assert f"{captured} is intact" in capsys.readouterr().out
    assert fake_gh.calls() == []


@pytest.mark.parametrize("forge_class", NAMES)
@pytest.mark.parametrize(
    ("mode", "kind", "line"),
    (
        ("not-json", "malformed", 2),
        ("whitespace", "non-canonical", 2),
        ("seal", "bad-seal", 2),
        ("edited", "bad-seal", 2),
        ("edited-resealed", "bad-payload", 2),
        ("removed-first", "broken-link", 1),
        ("removed-middle", "broken-link", 2),
        ("reordered", "broken-link", 1),
        ("removed-last", "head-mismatch", None),
        ("appended", "manifest-behind", None),
        ("deleted", "missing-file", None),
    ),
)
def test_every_failure_mode_is_named_for_every_class(captured, forge_class, mode, kind, line):
    path = captured / f"{forge_class}.jsonl"
    raw = path.read_bytes().splitlines(keepends=True)
    records = lines(path)
    if mode == "not-json":
        raw[1] = b"not a record\n"
    elif mode == "whitespace":
        raw[1] = raw[1].removesuffix(b"\n") + b" \n"
    elif mode == "seal":
        records[1]["sha256"] = "0" * 64
        raw[1] = ForgeSnapshot.canonical_bytes(records[1]) + b"\n"
    elif mode == "edited":
        records[1]["payload"] = {"id": "forged"}
        raw[1] = ForgeSnapshot.canonical_bytes(records[1]) + b"\n"
    elif mode == "edited-resealed":
        records[1]["payload"] = {"id": "forged"}
        raw[1] = ForgeSnapshot.canonical_bytes(resealed(records[1])) + b"\n"
    elif mode == "removed-first":
        raw = raw[1:]
    elif mode == "removed-middle":
        raw = [raw[0], raw[2]]
    elif mode == "reordered":
        raw = [raw[1], raw[0], raw[2]]
    elif mode == "removed-last":
        raw = raw[:-1]
    elif mode == "appended":
        extra = resealed({**records[-1], "prev": records[-1]["sha256"], "native_id": "late"})
        raw.append(ForgeSnapshot.canonical_bytes(extra) + b"\n")
    if mode == "deleted":
        path.unlink()
    else:
        path.write_bytes(b"".join(raw))

    found = broken(captured)
    assert set(found) == {forge_class}
    assert found[forge_class].kind == kind and found[forge_class].line == line
    assert found[forge_class].kind in ForgeSnapshot.BREAK_KINDS
    assert isinstance(found[forge_class], BreakInterface)
    assert path.name in found[forge_class].detail


def test_only_the_first_break_in_a_file_is_reported(captured):
    path = captured / "issue.jsonl"
    records = lines(path)
    records[0]["sha256"] = "0" * 64
    records[1]["sha256"] = "1" * 64
    write_lines(path, records)
    found = SnapshotVerifier(captured).verify()
    assert [(item.forge_class, item.line) for item in found] == [("issue", 1)]


def test_an_unlisted_class_file_is_named(captured):
    (captured / "mystery.jsonl").write_text("{}\n", encoding="utf-8")
    found = SnapshotVerifier(captured).verify()
    assert [(item.forge_class, item.kind) for item in found] == [("mystery", "unlisted-file")]


def test_a_manifest_entry_without_a_count_leaves_the_file_unexplained(captured):
    manifest = json.loads((captured / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8"))
    manifest["classes"]["issue"].pop("records")
    (captured / ForgeSnapshot.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    assert [item.kind for item in SnapshotVerifier(captured).verify()] == ["manifest-behind"]


def test_a_manifest_without_classes_leaves_every_file_unlisted(captured):
    manifest = json.loads((captured / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8"))
    manifest["classes"] = "nothing"
    (captured / ForgeSnapshot.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    kinds = {item.kind for item in SnapshotVerifier(captured).verify()}
    assert kinds == {"unlisted-file"}


def test_a_class_never_written_is_not_a_break(captured):
    (captured / "label.jsonl").unlink()
    manifest = json.loads((captured / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8"))
    manifest["classes"]["label"]["records"] = 0
    (captured / ForgeSnapshot.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    assert SnapshotVerifier(captured).verify() == ()


@pytest.mark.parametrize(
    "content",
    (
        None,
        "not json",
        "[]",
        '{"schema": "other/1"}',
        json.dumps({"schema": ForgeSnapshot.MANIFEST_SCHEMA}),
    ),
)
def test_a_missing_or_unrecognised_manifest_is_the_only_break_reported(captured, content):
    path = captured / ForgeSnapshot.MANIFEST_NAME
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    found = SnapshotVerifier(captured).verify()
    assert [(item.forge_class, item.kind) for item in found] == [
        ("manifest", "manifest-unreadable")
    ]


def test_the_command_exits_one_naming_the_first_break_in_each_file(captured, capsys):
    for name, index in (("issue", 1), ("label", 2)):
        path = captured / f"{name}.jsonl"
        records = lines(path)
        records[index]["payload"] = {"id": "forged"}
        write_lines(path, [*records[:index], resealed(records[index]), *records[index + 1 :]])
    assert Cli.main(["forge-snapshot", "--verify", str(captured)]) == 1
    err = capsys.readouterr().err
    assert "BROKEN issue:2 [bad-payload] issue.jsonl line 2 has an invalid payload_sha256" in err
    assert "BROKEN label:3 [bad-payload]" in err
    assert "is not intact: 2 break(s)" in err


def test_the_command_needs_exactly_one_of_out_and_verify(captured, capsys):
    assert Cli.main(["forge-snapshot"]) == 2
    assert Cli.main(["forge-snapshot", "--out", str(captured), "--verify", str(captured)]) == 2
    assert capsys.readouterr().err.count("exactly one of --out (capture) or --verify DIR") == 2


def test_the_store_and_the_verifier_share_one_definition_of_a_good_line(captured):
    checker = RecordChecker("github", REPO, "label")
    good = (captured / "label.jsonl").read_bytes().splitlines(keepends=True)[0]
    record, fault = checker.check(good, None)
    assert record is not None and fault == ""
    assert checker.check(good, "0" * 64) == (None, "does not link to the preceding record")
    assert checker.kind(b"nope", None) == "malformed"


def test_repository_metadata_is_one_record_of_the_repository_object(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=["repository-metadata"])

    (record,) = lines(snap / "repository-metadata.jsonl")
    assert (record["native_id"], record["native_class"]) == ("42", "repository")
    assert record["payload"] == world.repository
    assert fake_gh.calls() == [f"api repos/{REPO}"]


def test_a_temporary_clone_token_is_redacted_and_the_redaction_shows(fake_gh, snap):
    world = World.seeded()
    world.repository["temp_clone_token"] = "AAAA1111"
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=["repository-metadata"])

    (record,) = lines(snap / "repository-metadata.jsonl")
    assert record["payload"] == {**world.repository, "temp_clone_token": "[REDACTED]"}
    assert "AAAA1111" not in (snap / "repository-metadata.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (
            {"err": "HTTP 404: Not Found\n", "code": 1},
            f"`gh api repos/{REPO}` failed: HTTP 404: Not Found",
        ),
        ({"out": json.dumps([1, 2])}, f"`api repos/{REPO}` did not answer with a JSON object"),
    ],
)
def test_a_repository_that_cannot_be_read_is_could_not_look(fake_gh, snap, answer, problem):
    answers = World.seeded().answers()
    answers[f"api repos/{REPO}"] = answer
    fake_gh.script(answers)

    manifest = snapshot(snap).capture(classes=["repository-metadata"])

    entry = manifest["classes"]["repository-metadata"]
    assert (entry["status"], entry["problem"]) == ("could-not-look", problem)
    assert not (snap / "repository-metadata.jsonl").exists()


def test_commit_comments_are_walked_whole_and_written_only_when_changed(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["commit-comment"])

    second = snapshot(snap).capture(classes=["commit-comment"])["classes"]["commit-comment"]
    assert (second["observed"], second["appended"], second["unchanged"]) == (1, 0, 1)

    world.commit_comments.append({**world.commit_comments[0], "id": 4002, "body": "And this?"})
    fake_gh.script(world.answers())
    third = snapshot(snap).capture(classes=["commit-comment"])["classes"]["commit-comment"]
    assert (third["observed"], third["appended"], third["unchanged"]) == (2, 1, 1)
    assert World.listing(world.path("commit-comment")) in fake_gh.calls()


def test_a_declared_redaction_replaces_only_values_that_are_there():
    payload = {"a": {"b": "x", "k": 1}, "c": None, "t": "tok"}

    redacted = GithubForgeReader._redacted(payload, ("a.b", "c", "t", "d.e", "t.z"))

    assert redacted == {"a": {"b": "[REDACTED]", "k": 1}, "c": None, "t": "[REDACTED]"}
    assert payload == {"a": {"b": "x", "k": 1}, "c": None, "t": "tok"}


HEAD = "a" * 40
HEAD_CLASSES = ("check-run", "commit-status")


def test_check_runs_and_statuses_are_read_for_each_change_request_head(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=list(HEAD_CLASSES))

    for name, expected in zip(HEAD_CLASSES, (world.check_runs, world.statuses), strict=True):
        assert [r["payload"] for r in lines(snap / f"{name}.jsonl")] == expected[HEAD]
        assert World.listing(world.path(name, sha=HEAD)) in fake_gh.calls()
    assert "filter=all" in world.path("check-run", sha=HEAD)


def test_two_change_requests_on_one_head_list_its_checks_once(fake_gh, snap):
    world = World.seeded()
    world.pulls.append({**world.pulls[0], "id": 2003, "number": 3})
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=["check-run"])

    listing = World.listing(world.path("check-run", sha=HEAD))
    assert fake_gh.calls().count(listing) == 1


def test_only_the_heads_of_change_requests_walked_since_the_moment_are_read(fake_gh, snap):
    world = World.seeded()
    newer = {"ref": "feat/x", "sha": "e" * 40}
    world.pulls.append(
        {
            **world.pulls[0],
            "id": 2003,
            "number": 3,
            "head": newer,
            "updated_at": "2026-09-05T00:00:00Z",
        }
    )
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=["check-run"], since="2026-09-04T00:00:00Z")

    assert World.listing(world.path("check-run", sha="e" * 40)) in fake_gh.calls()
    assert World.listing(world.path("check-run", sha=HEAD)) not in fake_gh.calls()


@pytest.mark.parametrize("name", HEAD_CLASSES)
@pytest.mark.parametrize("head", [{"ref": "fix/crash"}, {"sha": "not-a-sha"}, None])
def test_a_change_request_with_no_head_sha_is_could_not_look(fake_gh, snap, name, head):
    world = World.seeded()
    world.pulls[0] = {**world.pulls[0], "head": head}
    fake_gh.script(world.answers())

    entry = snapshot(snap).capture(classes=[name])["classes"][name]

    assert entry["problem"] == (
        f"change request {world.pulls[0]['id']} has no head commit sha to list its"
        f" {name} records by"
    )
    assert not (snap / f"{name}.jsonl").exists()


def test_check_runs_whose_change_requests_could_not_be_listed_say_so(fake_gh, snap):
    world = World.seeded()
    answers = world.answers()
    answers[world.page(1)] = {"err": "HTTP 500\n", "code": 1}
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=["check-run"])["classes"]["check-run"]

    assert entry["problem"] == (
        "the change requests whose head commits these belong to could not be listed:"
        f" `gh api {world.page(1)[4:]}` failed: HTTP 500"
    )


@pytest.mark.parametrize(
    ("answer", "ending"),
    [
        ({"err": "HTTP 403\n", "code": 1}, "failed: HTTP 403"),
        (
            {"out": json.dumps([{"total_count": 0}])},
            "did not answer with pages holding `check_runs`",
        ),
        (
            {"out": json.dumps([{"total_count": 1, "check_runs": [1]}])},
            "listed something that is not a JSON object",
        ),
    ],
)
def test_a_check_run_listing_that_fails_or_is_malformed_is_could_not_look(
    fake_gh, snap, answer, ending
):
    world = World.seeded()
    answers = world.answers()
    answers[World.listing(world.path("check-run", sha=HEAD))] = answer
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=["check-run"])["classes"]["check-run"]

    assert entry["status"] == "could-not-look"
    assert entry["problem"].endswith(ending)
    assert not (snap / "check-run.jsonl").exists()


def test_one_walk_of_the_change_requests_serves_every_class_that_needs_them(fake_gh, snap):
    fake_gh.script(World.seeded().answers())

    snapshot(snap).capture(classes=["change-request", "review", *HEAD_CLASSES])

    assert sum(call.startswith(f"api repos/{REPO}/pulls?") for call in fake_gh.calls()) == 1


# -- timelines ----------------------------------------------------------------------------

TIMELINE_CLASSES = ("issue", "timeline-event")


def test_every_issue_timeline_is_read_once_per_issue(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=TIMELINE_CLASSES)

    records = lines(snap / "timeline-event.jsonl")
    assert [r["native_id"] for r in records] == ["1/labeled/6001", f"2/committed/{'a' * 40}"]
    assert records[0]["payload"] == world.timelines[1][0]
    calls = fake_gh.calls()
    for number in (1, 2):
        assert World.listing(world.path("timeline-event", number=number)) in calls
    assert sum(call.startswith(f"api repos/{REPO}/issues?") for call in calls) == 1


def test_commit_emails_in_a_timeline_are_redacted_and_say_so(fake_gh, snap):
    fake_gh.script(World.seeded().answers())

    snapshot(snap).capture(classes=TIMELINE_CLASSES)

    payload = lines(snap / "timeline-event.jsonl")[1]["payload"]
    redacted = {"name": "Bo", "email": CredentialShapes.REDACTED}
    assert payload["author"] == redacted and payload["committer"] == redacted
    assert "bo@example.invalid" not in (snap / "timeline-event.jsonl").read_text("utf-8")


def test_a_timeline_event_with_no_identity_is_named_by_its_content(fake_gh, snap):
    world = World.seeded()
    reference = {
        "event": "cross-referenced",
        "source": {"type": "issue", "issue": {"number": 9, "title": "Elsewhere"}},
        "created_at": "2026-09-01T09:00:00Z",
    }
    world.timelines[1].append(reference)
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=TIMELINE_CLASSES)
    again = snapshot(snap).capture(classes=TIMELINE_CLASSES)

    ids = [r["native_id"] for r in lines(snap / "timeline-event.jsonl")]
    assert f"1/cross-referenced/{ForgeSnapshot.digest(reference)}" in ids
    assert again["classes"]["timeline-event"]["appended"] == 0


def test_a_resume_reads_only_the_timelines_of_issues_updated_since(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    resume = snapshot(snap).capture()["resume_since"]
    world.issues[0] = {**world.issues[0], "updated_at": "2026-09-10T10:00:00Z"}
    fake_gh.script(world.answers(resume))
    fake_gh.forget()

    snapshot(snap, clock=Ticks("2026-09-11T00:00:00Z")).capture(
        classes=TIMELINE_CLASSES, since="resume"
    )

    calls = fake_gh.calls()
    assert World.listing(world.path("timeline-event", number=1)) in calls
    assert World.listing(world.path("timeline-event", number=2)) not in calls


@pytest.mark.parametrize(
    ("spoil", "problem"),
    [
        (
            "listing",
            "the issues these timelines belong to could not be listed:"
            " `gh api {path}` failed: HTTP 502: Bad Gateway",
        ),
        ("number", "issue 1001 has no number to list its timeline by"),
        ("timeline", "`gh api {timeline}` failed: HTTP 403"),
    ],
)
def test_a_timeline_that_cannot_be_read_is_could_not_look(fake_gh, snap, spoil, problem):
    world = World.seeded()
    answers = world.answers()
    path = world.path("issue")
    timeline = world.path("timeline-event", number=1)
    if spoil == "listing":
        answers[World.listing(path)] = {"err": "HTTP 502: Bad Gateway\n", "code": 1}
    elif spoil == "number":
        world.issues[0] = {**world.issues[0], "number": None}
        answers = World.seeded().answers()
        answers[World.listing(path)] = {"out": json.dumps([world.issues])}
    else:
        answers[World.listing(timeline)] = {"err": "HTTP 403\n", "code": 1}
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=["timeline-event"])["classes"]["timeline-event"]

    assert entry["status"] == "could-not-look"
    expected = problem.format(path=path, timeline=timeline)
    if spoil == "timeline":
        assert entry["problem"].endswith("failed: HTTP 403")
    else:
        assert entry["problem"] == expected
    assert not (snap / "timeline-event.jsonl").exists()


# -- traffic ------------------------------------------------------------------------------


def test_traffic_is_captured_as_views_clones_referrers_and_paths(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())

    manifest = snapshot(snap).capture(classes=["traffic"])

    records = lines(snap / "traffic.jsonl")
    assert [r["native_id"] for r in records] == [
        "views",
        "clones",
        "referrer:github.com",
        "path:/acme/widgets",
    ]
    assert [r["payload"] for r in records] == [
        world.traffic["views"],
        world.traffic["clones"],
        world.traffic["referrers"][0],
        world.traffic["paths"][0],
    ]
    assert manifest["classes"]["traffic"]["cursor"] is None


def test_a_new_day_of_traffic_appends_only_what_moved(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["traffic"])
    day = {"timestamp": "2026-09-10T00:00:00Z", "count": 6, "uniques": 2}
    views = world.traffic["views"]
    world.traffic["views"] = {"count": 20, "uniques": 4, "views": [*views["views"], day]}
    fake_gh.script(world.answers())

    entry = snapshot(snap).capture(classes=["traffic"])["classes"]["traffic"]

    assert (entry["observed"], entry["appended"], entry["unchanged"]) == (4, 1, 3)


@pytest.mark.parametrize(
    "endpoint", ["views?per=day", "clones?per=day", "popular/referrers", "popular/paths"]
)
def test_traffic_without_push_permission_is_a_named_could_not_look(fake_gh, snap, endpoint):
    answers = World.seeded().answers()
    answers[f"api repos/{REPO}/traffic/{endpoint}"] = {
        "err": "HTTP 403: Must have push access to repository\n",
        "code": 1,
    }
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=["traffic"])["classes"]["traffic"]

    assert entry["status"] == "could-not-look"
    assert entry["problem"] == (
        "could not read traffic (reading it needs push permission):"
        f" `gh api repos/{REPO}/traffic/{endpoint}` failed: HTTP 403: Must have push access"
        " to repository"
    )
    assert not (snap / "traffic.jsonl").exists()


def test_a_popular_listing_of_the_wrong_shape_is_could_not_look(fake_gh, snap):
    answers = World.seeded().answers()
    answers[f"api repos/{REPO}/traffic/popular/referrers"] = {"out": '{"referrer": "x"}'}
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=["traffic"])["classes"]["traffic"]

    assert entry["problem"] == (
        "could not read traffic (reading it needs push permission):"
        f" `api repos/{REPO}/traffic/popular/referrers` did not answer with a list of objects"
        " naming a `referrer`"
    )


def test_the_command_captures_traffic_alone_when_asked(fake_gh, snap, capsys):
    fake_gh.script(World.seeded().answers())

    code = Cli.main(["forge-snapshot", "--out", str(snap), "--repo", REPO, "--classes", "traffic"])

    out = capsys.readouterr().out
    assert code == 0
    assert "  traffic: 4 observed, 4 appended, 0 unchanged" in out
    assert "  issue: not selected" in out


# -- workflow runs ------------------------------------------------------------------------

RUNS = ("workflow-run",)


def test_workflow_runs_are_captured_with_commit_emails_redacted(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())

    snapshot(snap).capture(classes=RUNS)

    [record] = lines(snap / "workflow-run.jsonl")
    assert record["native_id"] == "2701"
    who = {"name": "Bo", "email": CredentialShapes.REDACTED}
    seeded = world.workflow_runs[0]
    assert record["payload"] == {
        **seeded,
        "head_commit": {**seeded["head_commit"], "author": who, "committer": who},
    }


def test_a_resumed_capture_asks_for_runs_created_since_the_cursor(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    resume = snapshot(snap).capture()["resume_since"]
    fake_gh.script(world.answers(resume))
    fake_gh.forget()

    snapshot(snap, clock=Ticks("2026-09-11T00:00:00Z")).capture(since="resume")

    call = World.listing(f"{world.path('workflow-run')}&created=%3E%3D{resume}")
    assert call in fake_gh.calls()


def test_a_run_still_in_progress_holds_the_resume_point_at_its_creation(fake_gh, snap):
    world = World.seeded()
    created = "2026-09-09T20:00:00Z"
    running = {
        **world.workflow_runs[0],
        "id": 2702,
        "status": "in_progress",
        "conclusion": None,
        "created_at": created,
        "updated_at": "2026-09-09T20:05:00Z",
    }
    world.workflow_runs.append(running)
    fake_gh.script(world.answers())
    first = snapshot(snap).capture()
    assert first["classes"]["workflow-run"]["cursor"] == created
    assert first["resume_since"] == created

    world.workflow_runs[-1] = {
        **running,
        "status": "completed",
        "conclusion": "success",
        "updated_at": "2026-09-10T01:00:00Z",
    }
    fake_gh.script(world.answers(created))
    fake_gh.forget()
    second = snapshot(snap, clock=Ticks("2026-09-11T00:00:00Z")).capture(since="resume")

    assert World.listing(f"{world.path('workflow-run')}&created=%3E%3D{created}") in fake_gh.calls()
    entry = second["classes"]["workflow-run"]
    assert (entry["observed"], entry["appended"]) == (1, 1)
    assert entry["cursor"] == "2026-09-10T23:55:01Z"


def test_a_hold_never_moves_a_cursor_forward():
    floor = "2026-09-10T00:00:00Z"
    earlier, later = "2026-09-09T20:00:00Z", "2026-09-12T00:00:00Z"

    assert ForgeSnapshot._cursor(None, None, None, floor, earlier) == earlier
    assert ForgeSnapshot._cursor(None, None, None, floor, later) == floor
    assert ForgeSnapshot._cursor(None, None, None, floor) == floor


def test_unfinished_runs_without_a_readable_creation_hold_nothing():
    unreadable = [
        {"status": "queued", "created_at": "soon"},
        {"status": "queued"},
        {"status": "completed", "created_at": "2026-09-01T00:00:00Z"},
    ]
    unfinished = [
        {"status": "queued", "created_at": "2026-09-03T00:00:00Z"},
        {"status": "in_progress", "created_at": "2026-09-02T00:00:00Z"},
    ]

    assert GithubForgeReader._unfinished(unreadable) is None
    assert GithubForgeReader._unfinished(unfinished) == "2026-09-02T00:00:00Z"


@pytest.mark.parametrize(
    ("answer", "ending"),
    [
        ({"err": "HTTP 403\n", "code": 1}, "failed: HTTP 403"),
        (
            {"out": json.dumps([{"total_count": 1}])},
            "did not answer with pages holding `workflow_runs`",
        ),
        (
            {"out": json.dumps([{"total_count": 1, "workflow_runs": [{"name": "no id"}]}])},
            "the forge listed a workflow_run with no `id`",
        ),
    ],
)
def test_a_workflow_run_listing_that_fails_or_is_malformed_is_could_not_look(
    fake_gh, snap, answer, ending
):
    world = World.seeded()
    answers = world.answers()
    answers[World.listing(world.path("workflow-run"))] = answer
    fake_gh.script(answers)

    entry = snapshot(snap).capture(classes=RUNS)["classes"]["workflow-run"]

    assert entry["status"] == "could-not-look"
    assert entry["problem"].endswith(ending)
    assert not (snap / "workflow-run.jsonl").exists()


def test_a_created_filter_that_reaches_githubs_cap_is_could_not_look(fake_gh, snap):
    world = World.seeded()
    template = world.workflow_runs[0]
    world.workflow_runs = [
        {**template, "id": 30000 + n, "created_at": "2026-09-09T23:58:00Z"} for n in range(1000)
    ]
    since = "2026-09-09T00:00:00Z"
    fake_gh.script(world.answers(since))

    entry = snapshot(snap).capture(classes=RUNS, since=since)["classes"]["workflow-run"]

    assert entry["problem"] == (
        f"GitHub lists at most 1000 workflow runs for a `created` filter and the walk from {since}"
        " reached it, so it may be partial; a full capture (no --since) reads every run"
    )
    assert not (snap / "workflow-run.jsonl").exists()


# -- rulesets and classic branch protection (#819) -----------------------------------------


def test_each_ruleset_is_captured_in_full_not_as_its_listing_summary(fake_gh, snap):
    world = World.seeded()
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["ruleset"])
    records = lines(snap / "ruleset.jsonl")
    assert [r["payload"] for r in records] == world.rulesets
    assert records[0]["native_id"] == "5001" and "rules" in records[0]["payload"]
    assert fake_gh.calls() == [
        World.listing(world.path("ruleset")),
        f"api repos/{REPO}/rulesets/5001?includes_parents=true",
    ]


def test_branch_protection_is_read_for_every_protected_branch(fake_gh, snap):
    world = World.seeded()
    world.protections["release/1.0"] = {"url": f"{API}/branches/release/1.0/protection"}
    fake_gh.script(world.answers())
    snapshot(snap).capture(classes=["branch-protection"])
    records = lines(snap / "branch-protection.jsonl")
    assert [r["native_id"] for r in records] == ["main", "release/1.0"]
    assert [r["payload"] for r in records] == list(world.protections.values())
    assert f"api repos/{REPO}/branches/release%2F1.0/protection" in fake_gh.calls()


def test_branch_protection_without_administration_is_a_named_could_not_look(fake_gh, snap):
    answers = World.seeded().answers()
    call = f"api repos/{REPO}/branches/main/protection"
    answers[call] = {"err": "HTTP 403: Must have admin rights to Repository.\n", "code": 1}
    fake_gh.script(answers)
    manifest = snapshot(snap).capture(classes=["branch-protection", "label"])
    entry = manifest["classes"]["branch-protection"]
    assert entry["status"] == "could-not-look"
    assert entry["problem"] == (
        "could not read the protection of branch 'main' (reading it needs administration"
        f" permission): `gh {call}` failed: HTTP 403: Must have admin rights to Repository."
    )
    assert not (snap / "branch-protection.jsonl").exists()
    assert manifest["complete"] is False
    assert manifest["classes"]["label"]["status"] == "captured"


def test_a_branch_the_forge_says_has_no_classic_protection_is_not_a_record(fake_gh, snap):
    # A branch a ruleset protects is listed as protected and has no classic protection: that
    # is GitHub's own answer, not a refusal to look.
    world = World.seeded()
    world.protections["develop"] = {}
    answers = world.answers()
    answers[f"api repos/{REPO}/branches/develop/protection"] = {
        "err": "gh: Branch not protected (HTTP 404)\n",
        "code": 1,
    }
    fake_gh.script(answers)
    snapshot(snap).capture(classes=["branch-protection"])
    assert [r["native_id"] for r in lines(snap / "branch-protection.jsonl")] == ["main"]


def test_a_repository_with_no_protected_branches_is_captured_as_having_none(fake_gh, snap):
    world = World.seeded()
    world.protections = {}
    fake_gh.script(world.answers())
    entry = snapshot(snap).capture(classes=["branch-protection"])["classes"]["branch-protection"]
    assert (entry["status"], entry["observed"]) == ("captured", 0)
    assert not (snap / "branch-protection.jsonl").exists()


@pytest.mark.parametrize(
    ("forge_class", "which", "code"),
    [
        ("ruleset", "listing", "502"),
        ("ruleset", "detail", "404"),
        ("branch-protection", "listing", "502"),
    ],
)
def test_a_failed_ruleset_or_protected_branch_listing_is_could_not_look(
    fake_gh, snap, forge_class, which, code
):
    world = World.seeded()
    answers = world.answers()
    call = (
        f"api repos/{REPO}/rulesets/5001?includes_parents=true"
        if which == "detail"
        else World.listing(world.path(forge_class))
    )
    answers[call] = {"err": f"HTTP {code}\n", "code": 1}
    fake_gh.script(answers)
    entry = snapshot(snap).capture(classes=[forge_class])["classes"][forge_class]
    assert entry["status"] == "could-not-look"
    assert entry["problem"].endswith(f"failed: HTTP {code}")


@pytest.mark.parametrize(
    ("forge_class", "listed", "problem"),
    [
        (
            "ruleset",
            [[{"name": "no id"}]],
            "the forge listed a repository_ruleset with no `id`",
        ),
        (
            "branch-protection",
            [[{"protected": True}]],
            "the forge listed a protected branch with no `name`",
        ),
    ],
)
def test_rulesets_and_protected_branches_the_forge_cannot_identify_are_refused(
    fake_gh, snap, forge_class, listed, problem
):
    world = World.seeded()
    answers = world.answers()
    answers[World.listing(world.path(forge_class))] = {"out": json.dumps(listed)}
    fake_gh.script(answers)
    entry = snapshot(snap).capture(classes=[forge_class])["classes"][forge_class]
    assert (entry["status"], entry["problem"]) == ("could-not-look", problem)
