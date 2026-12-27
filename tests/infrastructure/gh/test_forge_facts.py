# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Forgejo and GitLab translators into the facts the merge train and PR automation read."""

from __future__ import annotations

import pytest

from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.services.git_lab_facts import GitLabFacts
from vibey.infrastructure.gh.services.interfaces.forgejo_facts_interface import (
    ForgejoFactsInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_lab_facts_interface import GitLabFactsInterface
from vibey.infrastructure.gh.services.verdict import Verdict

PULL = {
    "number": 7,
    "title": "Add a thing",
    "body": "Body",
    "state": "open",
    "mergeable": True,
    "user": {"login": "ada"},
    "labels": [{"name": "bug"}, "not-a-label"],
    "head": {
        "ref": "topic",
        "sha": "abc",
        "repo_id": 2,
        "repo": {"name": "fork-r", "owner": {"login": "fork-o"}},
    },
    "base": {"ref": "develop", "repo_id": 1},
    "changed_files": 3,
}
MR = {
    "iid": 7,
    "title": "Add a thing",
    "description": None,
    "state": "opened",
    "has_conflicts": False,
    "detailed_merge_status": "mergeable",
    "author": {"username": "ada"},
    "labels": ["bug"],
    "sha": "abc",
    "source_branch": "topic",
    "target_branch": "develop",
    "source_project_id": 2,
    "target_project_id": 1,
    "changes_count": "3",
}
NOTES = [
    {
        "id": 1,
        "body": "hi",
        "author": {"username": "bo"},
        "created_at": "2026-09-22T10:00:00Z",
        "system": False,
        "noteable_type": "MergeRequest",
        "noteable_iid": 7,
    },
    {"id": 2, "body": "added 1 commit", "author": {"username": "ada"}, "system": True},
]


def _without(source, key):
    return {k: v for k, v in source.items() if k != key}


def test_forgejo_facts_translate_a_pull_request():
    expected = {
        "number": 7,
        "title": "Add a thing",
        "body": "Body",
        "state": "OPEN",
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "UNKNOWN",
        "reviewDecision": "",
        "statusCheckRollup": [],
        "author": {"login": "ada"},
        "labels": [{"name": "bug"}],
        "headRefOid": "abc",
        "headRefName": "topic",
        "baseRefName": "develop",
        "isCrossRepository": True,
        "changedFiles": 3,
    }
    facts = ForgejoFacts()
    assert facts.change_request(PULL, [], []) == expected
    assert facts.change_request({**PULL, "merged": True}, [], [])["state"] == "MERGED"
    assert facts.change_request({**PULL, "state": "closed"}, [], [])["state"] == "CLOSED"
    assert facts.draft({**PULL, "draft": True}) is True
    assert facts.draft({**PULL, "draft": False, "title": "WIP: x"}) is False
    assert facts.draft({**PULL, "title": "  wip: later"}) is True
    assert facts.draft({**PULL, "title": "[WIP] x"}) is True
    assert facts.draft(PULL) is False
    conflicting = facts.change_request({**PULL, "mergeable": False}, [], [])
    assert conflicting["mergeable"] == "CONFLICTING"
    unknown = facts.change_request(_without(PULL, "mergeable"), [], [])
    assert unknown["mergeable"] == "UNKNOWN"
    same_repo = {**PULL, "base": {"ref": "develop", "repo_id": 2}}
    assert facts.change_request(same_repo, [], [])["isCrossRepository"] is False
    no_repo_id = {**PULL, "head": {"ref": "topic", "sha": "abc"}}
    assert facts.change_request(no_repo_id, [], [])["isCrossRepository"] is False
    assert "changedFiles" not in facts.change_request(_without(PULL, "changed_files"), [], [])
    assert "changedFiles" not in facts.change_request({**PULL, "changed_files": True}, [], [])
    by_username = facts.change_request({**PULL, "user": {"username": "bo"}}, [], [])
    assert by_username["author"] == {"login": "bo"}
    bare = facts.change_request({"number": 1}, [], [])
    assert bare["author"] == {"login": ""}
    assert (bare["headRefOid"], bare["headRefName"], bare["baseRefName"]) == ("", "", "")
    assert bare["labels"] == []


def test_forgejo_facts_decide_the_review_and_the_rollup():
    facts = ForgejoFacts()
    assert facts.check_name("PR evaluate / gate (pull_request)") == "PR evaluate / gate"
    assert facts.check_name("Build (push)") == "Build"
    assert facts.check_name("A (b) (push)") == "A (b)"
    assert facts.check_name("CI") == "CI"
    assert facts.check_name("Upper (Push)") == "Upper (Push)"
    done = {
        "context": "CI (pull_request)",
        "status": "success",
        "created_at": "t1",
        "updated_at": "t2",
        "target_url": "u",
    }
    entry = {
        "name": "CI",
        "status": "COMPLETED",
        "conclusion": "SUCCESS",
        "startedAt": "t1",
        "completedAt": "t2",
        "detailsUrl": "u",
    }
    assert facts.rollup_entry(done) == entry
    pending = facts.rollup_entry({"context": "CI", "status": "pending"})
    assert pending["status"] == "IN_PROGRESS" and pending["conclusion"] is None
    assert (pending["startedAt"], pending["completedAt"], pending["detailsUrl"]) == ("", "", "")
    conclusions = {
        state: facts.rollup_entry({"context": "CI", "status": state})["conclusion"]
        for state in ("failure", "error", "warning", "skipped")
    }
    assert conclusions == {
        "failure": "FAILURE",
        "error": "FAILURE",
        "warning": "NEUTRAL",
        "skipped": None,
    }
    assert facts.rollup_entry({"context": "CI", "status": "skipped"})["status"] == "COMPLETED"
    ada = {"user": {"login": "ada"}, "state": "APPROVED"}
    bo_dismissed = {"user": {"login": "bo"}, "state": "REQUEST_CHANGES", "dismissed": True}
    ada_comment = {"user": {"login": "ada"}, "state": "COMMENT"}
    ada_changes = {"user": {"login": "ada"}, "state": "REQUEST_CHANGES"}
    bo_changes = {"user": {"login": "bo"}, "state": "REQUEST_CHANGES"}
    assert facts.review_decision([]) == ""
    assert facts.review_decision([ada, bo_dismissed]) == "APPROVED"
    assert facts.review_decision([ada, ada_comment]) == "APPROVED"
    assert facts.review_decision([ada_changes, ada]) == "APPROVED"
    assert facts.review_decision([ada, bo_changes]) == "CHANGES_REQUESTED"
    assert facts.review_decision([{"state": "APPROVED"}]) == "APPROVED"


def test_forgejo_check_result_and_comment():
    facts = ForgejoFacts()
    assert facts.check_result({"context": "CI (push)", "status": "error"}, "abc") == CheckResult(
        "CI", "abc", "failure"
    )
    states = {
        state: facts.check_result({"context": "CI", "status": state}, "abc").conclusion
        for state in ("success", "warning", "pending")
    }
    assert states == {"success": "success", "warning": "neutral", "pending": ""}
    raw = {
        "id": 5,
        "html_url": "https://f/x#c5",
        "body": "hi",
        "user": {"login": "ada"},
        "created_at": "t1",
    }
    expected = {
        "id": "5",
        "url": "https://f/x#c5",
        "body": "hi",
        "author": {"login": "ada"},
        "createdAt": "t1",
    }
    assert facts.comment(raw) == expected
    sparse = {"id": 6, "user": {"username": "bo"}}
    empty = {"id": "6", "url": "", "body": "", "author": {"login": "bo"}, "createdAt": ""}
    assert facts.comment(sparse) == empty
    threaded = facts.threaded(PULL, [], [], [{"id": 5, "user": {"login": "ada"}}])
    assert threaded["headRepository"] == {"name": "fork-r"}
    assert threaded["headRepositoryOwner"] == {"login": "fork-o"}
    assert len(threaded["comments"]) == 1 and "changedFiles" not in threaded
    headless = {**PULL, "head": {"ref": "topic", "sha": "abc"}}
    bare = facts.threaded(headless, [], [], [])
    assert bare["headRepository"] == {"name": ""}
    assert bare["headRepositoryOwner"] == {"login": ""}
    assert isinstance(facts, ForgejoFactsInterface)


def test_gitlab_facts_translate_a_merge_request():
    facts = GitLabFacts()
    plain = facts.change_request(MR, [], {})
    assert (plain["number"], plain["body"], plain["state"]) == (7, "", "OPEN")
    assert (plain["isDraft"], plain["mergeable"]) == (False, "MERGEABLE")
    assert (plain["mergeStateStatus"], plain["reviewDecision"]) == ("UNKNOWN", "")
    assert plain["author"] == {"login": "ada"} and plain["labels"] == [{"name": "bug"}]
    assert (plain["headRefOid"], plain["headRefName"], plain["baseRefName"]) == (
        "abc",
        "topic",
        "develop",
    )
    assert plain["isCrossRepository"] is True and plain["changedFiles"] == 3
    assert facts.state({"state": "merged"}) == "MERGED"
    assert facts.state({"state": "closed"}) == "CLOSED"
    assert facts.draft({"draft": True}) is True
    assert facts.draft({"work_in_progress": True}) is True
    assert facts.draft(MR) is False
    assert facts.change_request({**MR, "has_conflicts": True}, [], {})["mergeable"] == (
        "CONFLICTING"
    )
    behind = facts.change_request({**MR, "detailed_merge_status": "need_rebase"}, [], {})
    assert behind["mergeStateStatus"] == "BEHIND"
    approved = {"approved": True, "approved_by": [{"user": {"username": "bo"}}]}
    assert facts.change_request(MR, [], approved)["reviewDecision"] == "APPROVED"
    assert facts.review_decision({"approved": True}) == ""
    assert facts.review_decision({"approved": True, "approved_by": []}) == ""
    assert facts.review_decision({"approved": False, "approved_by": [{"user": {}}]}) == ""
    requested = {**MR, "detailed_merge_status": "requested_changes"}
    assert facts.change_request(requested, [], approved)["reviewDecision"] == "CHANGES_REQUESTED"
    done = {
        "name": "CI",
        "status": "success",
        "started_at": "t1",
        "finished_at": "t2",
        "target_url": "u",
    }
    entry = {
        "name": "CI",
        "status": "COMPLETED",
        "conclusion": "SUCCESS",
        "startedAt": "t1",
        "completedAt": "t2",
        "detailsUrl": "u",
    }
    assert facts.rollup_entry(done) == entry
    running = facts.rollup_entry({"name": "CI", "status": "running", "created_at": "t0"})
    assert (running["status"], running["conclusion"]) == ("IN_PROGRESS", None)
    assert (running["startedAt"], running["completedAt"], running["detailsUrl"]) == ("t0", "", "")
    conclusions = {
        status: facts.rollup_entry({"name": "CI", "status": status})["conclusion"]
        for status in ("failed", "canceled", "skipped")
    }
    assert conclusions == {"failed": "FAILURE", "canceled": "CANCELLED", "skipped": "SKIPPED"}
    results = {
        status: facts.check_result({"name": "CI", "status": status}, "abc").conclusion
        for status in ("success", "failed", "canceled", "skipped", "running")
    }
    assert results == {
        "success": "success",
        "failed": "failure",
        "canceled": "cancelled",
        "skipped": "skipped",
        "running": "",
    }
    assert facts.check_result({"name": "CI", "status": "success"}, "abc").name == "CI"
    assert (
        facts.change_request({**MR, "changes_count": "1000+"}, [], {}).get("changedFiles") is None
    )
    assert "changedFiles" not in facts.change_request(_without(MR, "changes_count"), [], {})
    project = {"path": "fork-r", "namespace": {"full_path": "fork-o"}}
    threaded = facts.threaded(MR, [], {}, NOTES, project)
    comment = {
        "id": "1",
        "url": "",
        "body": "hi",
        "author": {"login": "bo"},
        "createdAt": "2026-09-22T10:00:00Z",
        "noteable_type": "MergeRequest",
        "noteable_iid": 7,
    }
    assert threaded["comments"] == [comment]
    assert threaded["headRepository"] == {"name": "fork-r"}
    assert threaded["headRepositoryOwner"] == {"login": "fork-o"}
    alone = facts.threaded(MR, [], {}, [], {})
    assert alone["headRepository"] == {"name": ""}
    assert alone["headRepositoryOwner"] == {"login": ""}
    assert isinstance(facts, GitLabFactsInterface)


@pytest.mark.parametrize("threaded", [False, True])
def test_fact_keys_are_exactly_the_schema(threaded):
    forgejo, gitlab = ForgejoFacts(), GitLabFacts()
    if threaded:
        keys = set(Forge.THREADED_CHANGE_REQUEST_FACT_KEYS)
        assert set(forgejo.threaded(PULL, [], [], [])) == keys
        assert set(gitlab.threaded(MR, [], {}, [], {})) == keys
        return
    keys = set(Forge.CHANGE_REQUEST_FACT_KEYS)
    assert set(forgejo.change_request(PULL, [], [])) == keys
    assert set(gitlab.change_request(MR, [], {})) == keys
    without = keys - {"changedFiles"}
    assert set(forgejo.change_request(_without(PULL, "changed_files"), [], [])) == without
    assert set(gitlab.change_request({**MR, "changes_count": "1000+"}, [], {})) == without


def test_the_facts_feed_the_unchanged_merge_judge(tmp_path):
    cfg = GhConfig(root=tmp_path, trusted_authors=("ada",))
    gates = ("PR evaluate / gate", "PR review / gate")
    pull = {
        "number": 7,
        "title": "Add a thing",
        "state": "open",
        "mergeable": True,
        "user": {"login": "ada"},
        "head": {"ref": "topic", "sha": "abc", "repo_id": 1},
        "base": {"ref": "develop", "repo_id": 1},
    }
    statuses = [{"context": f"{gate} (pull_request)", "status": "success"} for gate in gates]
    reviews = [{"user": {"login": "bo"}, "state": "APPROVED"}]
    assert Verdict.judge(ForgejoFacts().change_request(pull, statuses, reviews), cfg).ready
    mr = {**MR, "source_project_id": 1, "target_project_id": 1}
    gitlab_statuses = [{"name": gate, "status": "success"} for gate in gates]
    approvals = {"approved": True, "approved_by": [{"user": {"username": "bo"}}]}
    facts = GitLabFacts().change_request(mr, gitlab_statuses, approvals)
    assert Verdict.judge(facts, cfg).ready
