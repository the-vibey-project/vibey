# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replaying a forge snapshot into Forgejo, and comparing what comes back (#1575).

The target is `FakeForgejo` behind the real `ForgejoForge` adapter. Nothing leaves the
machine, so this proves the replay and the comparison, not the round trip on a real server:
that stays owed to an operator-run proof.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.forgejo_server import FakeForgejo
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.replay_report import ReplayReport
from vibey.infrastructure.gh.models.replayed_object import ReplayedObject
from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
from vibey.infrastructure.gh.services.forge_replay import ForgeReplay
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.forgejo_restore import ForgejoRestore
from vibey.infrastructure.gh.services.interfaces.forge_replay_interface import (
    ForgeReplayInterface,
)
from vibey.infrastructure.gh.services.restored_body import RestoredBody
from vibey.infrastructure.gh.services.round_trip_comparison import RoundTripComparison

SOURCE = "octo/source"
TARGET = "octo/restored"
AT = "2026-12-27T00:00:00Z"


def _issue(native: int, number: int, **extra: Any) -> tuple[str, dict[str, Any]]:
    payload = {
        "id": native,
        "number": number,
        "title": f"Issue {number}",
        "body": "Body with @someone\n\nand two paragraphs",
        "state": "open",
        "labels": [],
        "user": {"login": "ada"},
        "created_at": AT,
        **extra,
    }
    return str(native), payload


def _comment(
    native: int, number: int, body: str | None = "a comment"
) -> tuple[str, dict[str, Any]]:
    url = f"https://api.github.com/repos/{SOURCE}/issues/{number}"
    return str(native), {"id": native, "issue_url": url, "body": body, "created_at": AT}


def _source(root: Path) -> JsonlSnapshotStore:
    store = JsonlSnapshotStore(root, forge="github", repository=SOURCE)
    label = {"id": 1, "name": "bug", "color": "FF0000", "description": None}
    store.append("label", "label", AT, [("1", label)])
    store.append(
        "issue",
        "issue",
        AT,
        [
            _issue(20, 7, state="closed", labels=[{"name": "bug"}]),
            _issue(10, 3, body=None),
            _issue(30, 8, pull_request={"url": "x"}),
        ],
    )
    # A later record of the same issue supersedes the first.
    store.append("issue", "issue", AT, [_issue(10, 3, body=None, title="Renamed")])
    store.append(
        "comment",
        "issue_comment",
        AT,
        [_comment(100, 7), _comment(101, 3, None), _comment(102, 8), ("103", {"id": 103})],
    )
    store.append("change-request", "pull_request", AT, [("40", {"id": 40})])
    store.append("check-run", "check_run", AT, [("50", {"id": 50})])
    store.write_manifest(
        {"schema": ForgeSnapshot.MANIFEST_SCHEMA, "forge": "github", "repository": SOURCE}
    )
    return store


def _adapter(root: Path, server: FakeForgejo) -> ForgejoForge:
    return ForgejoForge(root=root, repository=TARGET, transport=server)


def _forge_replay(root: Path, server: FakeForgejo, **paging: int) -> ForgeReplay:
    adapter = _adapter(root, server)
    restore = ForgejoRestore(root, TARGET, server, **{"per_page": 2, **paging})
    return ForgeReplay(adapter, restore)


def _recapture(root: Path, server: FakeForgejo) -> JsonlSnapshotStore:
    reader = ForgejoRestore(root, TARGET, server, per_page=2)
    store = JsonlSnapshotStore(root / "again", forge="forgejo", repository=TARGET)
    ForgeSnapshot(reader, store).capture(classes=list(ForgeReplay.REPLAYED))
    return store


def _replayed(tmp_path: Path, server: FakeForgejo):
    replay = _forge_replay(tmp_path, server)
    plan = replay.plan(_source(tmp_path / "source"), "github", SOURCE)
    return replay, plan, replay.replay(plan)


def test_the_round_trip_is_identical_once_ids_are_mapped(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET, cap=2)
    replay, plan, report = _replayed(tmp_path, server)

    assert isinstance(replay, ForgeReplayInterface)
    assert report.problem == ""
    assert RoundTripComparison().compare(plan, report, _recapture(tmp_path, server)) == ()
    assert [(i["title"], i["state"]) for i in server.issues] == [
        ("Renamed", "open"),
        ("Issue 7", "closed"),
    ]
    assert ReplayedObject("comment", "101", "701", "1") in report.objects
    body = server.issues[1]["body"]
    assert body.startswith("> Machine-restored by vibey from github octo/source #7.")
    assert "`ada`" in body


def test_what_cannot_be_restored_is_named(tmp_path: Path) -> None:
    _, plan, _ = _replayed(tmp_path, FakeForgejo(TARGET))
    subjects = {excluded.subject for excluded in plan.exclusions}

    assert {
        "comment (2)",
        "change-request, from a fork (1)",
        "check-run (1)",
        "authors",
    } <= subjects


def test_a_second_run_writes_nothing_new(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    replay, plan, first = _replayed(tmp_path, server)
    second = replay.replay(plan)

    assert second == first
    assert (len(server.issues), len(server.comments), len(server.labels)) == (2, 2, 1)


@pytest.mark.parametrize(
    ("refuse", "said"),
    [
        (("GET", "issues"), "500"),
        (("POST", "labels"), "label 'bug'"),
        (("POST", "issues"), "issue #3"),
        (("PATCH", "issues/2"), "closing issue #7"),
        (("POST", "issues/2/comments"), "comment 100"),
    ],
)
def test_a_refused_write_stops_and_says_where(
    tmp_path: Path, refuse: tuple[str, str], said: str
) -> None:
    server = FakeForgejo(TARGET)
    server.refuse = refuse
    _, _, report = _replayed(tmp_path, server)

    assert said in report.problem


def test_a_target_holding_someone_elses_issue_is_refused_unwritten(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    server.issues.append({"number": 1, "body": "mine", "state": "closed", "labels": []})
    _, _, report = _replayed(tmp_path, server)

    assert "did not write" in report.problem
    assert server.writes == 0


def test_a_target_that_never_ends_its_listing_stops(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    server.issues.append(
        {"number": 1, "state": "open", "body": "<!-- vibey-restored: x -->", "labels": []}
    )
    replay = _forge_replay(tmp_path, server, max_pages=1)

    report = replay.replay(replay.plan(_source(tmp_path / "s"), "github", SOURCE))

    assert "more than 1 pages" in report.problem


def test_differences_are_reported_by_field(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    _, plan, report = _replayed(tmp_path, server)
    server.issues[0]["title"] = "Edited"
    server.comments[0]["issue_url"] = "https://forge.invalid/issues/9"
    del server.comments[1]
    server.comments.append({"id": 999, "body": "extra", "issue_url": "x/1"})
    unmapped = ReplayReport(tuple(o for o in report.objects if o.forge_class != "label"))

    found = RoundTripComparison().compare(plan, unmapped, _recapture(tmp_path, server))

    assert {(d.forge_class, d.field) for d in found} == {
        ("label", "missing"),
        ("issue", "title"),
        ("comment", "parent"),
        ("comment", "missing"),
        ("comment", "unexpected"),
    }


def test_an_unmarked_or_unclosed_marker_is_not_one() -> None:
    body = RestoredBody()

    assert body.marked("plain") == "" and body.original("plain") == "plain"
    assert body.marked("<!-- vibey-restored: never closed") == ""


class _Selector(ForgeSelector):
    """The real selector, whose re-capture reads the same fake server."""

    def __init__(self, server: FakeForgejo) -> None:
        def forgejo(cfg):
            return ForgejoForge(root=cfg.root, repository=cfg.platform.repository, transport=server)

        super().__init__({ForgeKind.FORGEJO: forgejo})


def _run(server: FakeForgejo, *argv: str) -> int:
    services = CliServices(forge_selector=lambda: _Selector(server))
    return Cli.main(["forge-replay", *argv], services=services)


def test_the_command_is_a_dry_run_unless_told_to_apply(tmp_path: Path, capsys) -> None:
    _source(tmp_path / "source")
    server = FakeForgejo(TARGET)

    assert _run(server, str(tmp_path / "source")) == 0
    assert server.writes == 0
    assert "dry run" in capsys.readouterr().out


def test_the_command_replays_and_records_the_evidence(tmp_path: Path, capsys) -> None:
    _source(tmp_path / "source")
    server = FakeForgejo(TARGET)
    out = tmp_path / "out"
    argv = (str(tmp_path / "source"), "--apply", "--repo", TARGET, "--out", str(out))

    assert _run(server, *argv) == 0
    evidence = json.loads((out / "round-trip.json").read_text(encoding="utf-8"))
    assert evidence["differences"] == []
    assert len(evidence["source_manifest_sha256"]) == 64
    assert evidence["target"] == {"forge": "forgejo", "repository": TARGET}

    server.issues[0]["title"] = "Edited"
    assert _run(server, *argv) == 1
    assert "DIFFERS issue 10 title" in capsys.readouterr().err


def test_the_command_says_why_it_could_not(tmp_path: Path, capsys) -> None:
    _source(tmp_path / "source")
    server = FakeForgejo(TARGET)
    source = str(tmp_path / "source")
    apply = ("--apply", "--repo", TARGET, "--out", str(tmp_path / "out"))

    assert _run(server, source, "--apply") == 2
    assert _run(server, str(tmp_path / "nothing")) == 1
    server.refuse = ("POST", "labels")
    assert _run(server, source, *apply) == 1
    assert "rerun to finish" in capsys.readouterr().err

    server.refuse = None
    (tmp_path / "out").write_text("a file where a directory belongs", encoding="utf-8")
    assert _run(server, source, *apply) == 1
    assert "not verified" in capsys.readouterr().err


def test_the_command_reports_a_target_it_could_not_read_back(tmp_path: Path, capsys) -> None:
    _source(tmp_path / "source")

    class Deaf(FakeForgejo):
        def survey(self, args, *, cwd=None, stdin=None):
            if self.writes and len(args) == 1 and "issues/comments" in args[0]:
                return None, "Forgejo API error 500: down"
            return super().survey(args, cwd=cwd, stdin=stdin)

    out = str(tmp_path / "out")
    code = _run(Deaf(TARGET), str(tmp_path / "source"), "--apply", "--repo", TARGET, "--out", out)

    assert code == 1
    assert "could not be read back: comment" in capsys.readouterr().err


def test_a_snapshot_with_every_comment_restorable_excludes_none(tmp_path: Path) -> None:
    store = JsonlSnapshotStore(tmp_path, forge="github", repository=SOURCE)
    replay = _forge_replay(tmp_path, FakeForgejo(TARGET))

    plan = replay.plan(store, "github", SOURCE)

    assert plan.exclusions == ForgeReplay.LOST_FIELDS


def test_the_command_uses_the_declared_forgejo_host(tmp_path: Path, monkeypatch) -> None:
    _source(tmp_path / "source")
    (tmp_path / ".vibey-gh.toml").write_text(
        '[platform]\nkind = "forgejo"\nhost = "forge.invalid"\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "out"
    argv = ("source", "--apply", "--repo", TARGET, "--out", str(out))

    assert _run(FakeForgejo(TARGET), *argv) == 0
    evidence = json.loads((out / "round-trip.json").read_text(encoding="utf-8"))
    assert evidence["instance"] == "forge.invalid"


def _full_source(root: Path) -> JsonlSnapshotStore:
    """One of every class a restore writes, and one of each it must leave behind."""
    store = _source(root)
    user = {"login": "ada"}
    repo = {"full_name": SOURCE}

    def pull(number: int, head: str, **extra: Any) -> tuple[str, dict[str, Any]]:
        payload = {
            "id": 1000 + number,
            "number": number,
            "title": f"Change {number}",
            "body": "why",
            "state": "open",
            "labels": [],
            "user": user,
            "created_at": AT,
            "base": {"ref": "main"},
            "head": {"ref": head, "repo": repo},
            **extra,
        }
        return str(1000 + number), payload

    store.append(
        "change-request",
        "pull_request",
        AT,
        [
            pull(11, "feature", labels=[{"name": "bug"}]),
            pull(12, "dropped", state="closed"),
            pull(13, "deleted-branch"),
            pull(14, "done", state="closed", merged_at=AT),
        ],
    )

    def review(native: int, number: int, state: str) -> tuple[str, dict[str, Any]]:
        url = f"https://api.github.com/repos/{SOURCE}/pulls/{number}"
        payload = {"id": native, "pull_request_url": url, "state": state, "body": ""}
        return str(native), {**payload, "user": user, "submitted_at": AT}

    store.append(
        "review",
        "pull_request_review",
        AT,
        [
            review(200, 11, "APPROVED"),
            review(201, 13, "COMMENTED"),
            review(202, 11, "PENDING"),
            review(203, 14, "APPROVED"),
        ],
    )
    store.append(
        "comment", "issue_comment", AT, [_comment(110, 11), _comment(111, 13, "on a lost one")]
    )
    store.append(
        "milestone",
        "milestone",
        AT,
        [
            ("60", {"id": 60, "title": "v1", "description": "goal", "state": "closed"}),
            ("61", {"id": 61, "title": "v2", "state": "open", "due_on": AT, "creator": user}),
        ],
    )
    tags = [("v1", "aaa"), ("mirrored", "bbb"), ("moved", "aaa"), ("orphan", "zzz")]
    store.append(
        "tag", "tag", AT, [(name, {"name": name, "commit": {"sha": sha}}) for name, sha in tags]
    )

    def release(native: int, tag: str) -> tuple[str, dict[str, Any]]:
        payload = {"id": native, "tag_name": tag, "name": f"Release {tag}", "body": "notes"}
        return str(native), {**payload, "prerelease": True, "author": user, "created_at": AT}

    store.append("release", "release", AT, [release(70, "v1"), release(71, "orphan")])
    return store


def _mirrored() -> FakeForgejo:
    """A target whose git history was mirrored first."""
    server = FakeForgejo(TARGET, cap=2)
    server.branches = {"main", "feature", "dropped", "done"}
    server.commits = {"aaa", "bbb"}
    server.tags = [
        {"name": "mirrored", "commit": {"sha": "bbb"}},
        {"name": "moved", "commit": {"sha": "bbb"}},
    ]
    return server


def test_every_writable_class_is_restored_and_compares_identical(tmp_path: Path) -> None:
    server = _mirrored()
    replay = _forge_replay(tmp_path, server)
    plan = replay.plan(_full_source(tmp_path / "source"), "github", SOURCE)

    report = replay.replay(plan)

    assert report.problem == ""
    captured = JsonlSnapshotStore(tmp_path / "again", forge="forgejo", repository=TARGET)
    reader = ForgejoRestore(tmp_path, TARGET, server, per_page=2)
    ForgeSnapshot(reader, captured).capture(classes=list(ForgeReplay.REPLAYED))
    assert RoundTripComparison().compare(plan, report, captured) == ()
    assert [(p["title"], p["state"]) for p in server.pulls] == [
        ("Change 11", "open"),
        ("Change 12", "closed"),
    ]
    assert [m["title"] for m in server.milestones] == ["v1", "v2"]
    assert [r["tag_name"] for r in server.releases] == ["v1"]
    assert sorted(t["name"] for t in server.tags) == ["mirrored", "moved", "v1"]
    (review,) = server.reviews
    assert review["event"] == "COMMENT"
    assert "Source verdict: APPROVED. This comment approves nothing." in review["body"]
    left = {excluded.subject for excluded in report.exclusions}
    assert {
        "change-request, merged (1)",
        "review (2)",
        "change-request #13",
        "comment 111",
        "review 201",
        "tag moved",
        "tag orphan",
        "release orphan",
    } <= left

    writes = server.writes
    again = replay.replay(plan)
    assert again == report
    # Labels are updated and states are closed again; nothing new is created.
    assert (len(server.pulls), len(server.releases), len(server.reviews)) == (2, 1, 1)
    assert server.writes - writes < writes


@pytest.mark.parametrize(
    ("refuse", "said"),
    [
        (("GET", "milestones"), "500"),
        (("GET", "pulls/1/reviews"), "500"),
        (("POST", "milestones"), "milestone 'v1'"),
        (("GET", "tags/v1"), "tag 'v1'"),
        (("GET", "git/commits/aaa"), "tag 'v1'"),
        (("POST", "tags"), "tag 'v1'"),
        (("POST", "releases"), "release 'v1'"),
        (("GET", "branches/main"), "change request #11"),
        (("POST", "pulls"), "change request #11"),
        (("POST", "issues/3/labels"), "labelling change request #11"),
        (("PATCH", "pulls/4"), "closing change request #12"),
        (("POST", "pulls/3/reviews"), "review 200"),
    ],
)
def test_a_refused_call_for_the_other_classes_stops_and_says_where(
    tmp_path: Path, refuse: tuple[str, str], said: str
) -> None:
    server = _mirrored()
    source = _full_source(tmp_path / "source")
    replay = _forge_replay(tmp_path, server)
    plan = replay.plan(source, "github", SOURCE)
    if refuse == ("GET", "pulls/1/reviews"):
        server.pulls.append(
            {"number": 1, "body": "<!-- vibey-restored: x -->", "state": "open", "labels": []}
        )
    server.refuse = refuse

    assert said in replay.replay(plan).problem


def test_a_release_whose_tag_cannot_be_read_stops(tmp_path: Path) -> None:
    server = _mirrored()
    replay = _forge_replay(tmp_path, server)
    store = JsonlSnapshotStore(tmp_path / "s", forge="github", repository=SOURCE)
    store.append("release", "release", AT, [("70", {"id": 70, "tag_name": "v1"})])
    server.refuse = ("GET", "tags/v1")

    assert "release 'v1'" in replay.replay(replay.plan(store, "github", SOURCE)).problem


def test_a_change_request_the_target_will_not_open_is_named_and_passed_over(
    tmp_path: Path,
) -> None:
    class NoDiff(FakeForgejo):
        def survey(self, args, *, cwd=None, stdin=None):
            if list(args[1:2]) == ["POST"] and args[0].endswith("/pulls"):
                return None, "Forgejo API error 422: no changes"
            return super().survey(args, cwd=cwd, stdin=stdin)

    server = NoDiff(TARGET)
    server.branches = {"main", "feature"}
    replay = _forge_replay(tmp_path, server)
    report = replay.replay(replay.plan(_full_source(tmp_path / "s"), "github", SOURCE))

    assert report.problem == ""
    assert ("change-request", "1011") in report.skipped


def test_a_target_holding_someone_elses_release_is_refused_unwritten(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    server.releases.append({"id": 1, "tag_name": "v0", "body": "mine"})
    _, _, report = _replayed(tmp_path, server)

    assert "did not write (tag_name v0)" in report.problem.replace(" this replay", "")
    assert server.writes == 0


def test_every_snapshot_class_is_written_or_says_why_not() -> None:
    names = {spec.name for spec in ForgeSnapshot.classes()}

    assert set(ForgeReplay.REPLAYED) | set(ForgeReplay.UNWRITTEN) == names
    assert not set(ForgeReplay.REPLAYED) & set(ForgeReplay.UNWRITTEN)


def test_the_restore_target_says_what_it_could_not_read(tmp_path: Path) -> None:
    server = FakeForgejo(TARGET)
    restore = ForgejoRestore(tmp_path, TARGET, server)

    assert restore.has_branch("nope") == (False, "")
    server.refuse = ("GET", "labels")
    assert "500" in restore.read("label", None).problem
    server.refuse = None
    server.labels.append({"name": "no id"})
    assert "no `id`" in restore.read("label", None).problem
    server.refuse = ("GET", "pulls")
    assert "500" in restore.listing("review")[1]
    server.pulls.append({"number": 1, "state": "open"})
    server.refuse = ("GET", "pulls/1/reviews")
    assert "500" in restore.listing("review")[1]


def test_an_answer_of_the_wrong_shape_is_a_problem(tmp_path: Path) -> None:
    class Odd:
        def survey(self, args, *, cwd=None, stdin=None):
            return ({} if "page=" in args[0] else []), ""

    restore = ForgejoRestore(tmp_path, TARGET, Odd())

    assert "other than a list" in restore.listing("label")[1]
    assert "other than an object" in restore.has_commit("aaa")[1]
    assert "review's id" in restore.create_review(1, "b")[1]


def test_an_unmarked_review_on_a_restored_change_request_is_left_alone(tmp_path: Path) -> None:
    server = _mirrored()
    replay = _forge_replay(tmp_path, server)
    plan = replay.plan(_full_source(tmp_path / "s"), "github", SOURCE)
    replay.replay(plan)
    server.reviews.append(
        {"id": 999, "pull_request_url": server.reviews[0]["pull_request_url"], "body": "mine"}
    )

    assert replay.replay(plan).problem == ""


def test_the_command_names_what_the_target_could_not_take(tmp_path: Path, capsys) -> None:
    _full_source(tmp_path / "source")
    argv = (str(tmp_path / "source"), "--apply", "--repo", TARGET, "--out", str(tmp_path / "out"))

    assert _run(_mirrored(), *argv) == 0
    out = capsys.readouterr().out
    assert "3 change request(s)" in out
    assert "not restored: tag orphan: its commit is not on the target" in out
