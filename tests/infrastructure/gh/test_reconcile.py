# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reconciling branches stranded by a realign rewrite.

This module rewrites and deletes branches, so most of what matters here is what it
*refuses* to touch. A permanent branch must be unreachable from every mutating path, a
fork must never be mutated at all, and a contributor's own work must survive untouched no
matter how inconvenient its conflict is.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.branch_facts import BranchFacts
from vibey.infrastructure.gh.models.branch_sync_config import BranchSyncConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.realign_config import RealignConfig
from vibey.infrastructure.gh.services.decision import Decision
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.reconcile import Reconcile


def cfg(tmp_path: Path, **realign) -> GhConfig:
    return GhConfig(root=tmp_path, realign=RealignConfig(**realign))


def facts(**changes) -> BranchFacts:
    value = dict(number=7, branch="vibey-gh/issue/1-abc", fork=False, unique_commits=1, behind=True)
    value.update(changes)
    return BranchFacts(**value)


def completed(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


# ------------------------------------------------------------------------ policy


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"automation_prefixes": ()}, "must not be empty"),
        ({"automation_prefixes": ("a", "a")}, "must be unique"),
        ({"automation_prefixes": (" ",)}, "must be non-empty"),
        ({"automation_prefixes": ("-bad/",)}, "safe ref prefixes"),
        ({"automation_prefixes": ("/bad/",)}, "safe ref prefixes"),
        ({"automation_prefixes": ("a/../b",)}, "safe ref prefixes"),
        ({"automation_prefixes": ("a:b",)}, "safe ref prefixes"),
    ],
)
def test_invalid_realign_configuration_is_rejected(kwargs, match):
    with pytest.raises(ValueError, match=match):
        RealignConfig(**kwargs)


@pytest.mark.parametrize("value", [-1, 11])
def test_an_out_of_range_self_heal_budget_is_rejected(value):
    with pytest.raises(ValueError, match="between 0 and 10"):
        BranchSyncConfig(max_self_heals=value)


def test_an_empty_prefix_list_is_allowed_when_reconciliation_is_off():
    assert RealignConfig(reconcile_branches=False, automation_prefixes=()).automation_prefixes == ()


@pytest.mark.parametrize("branch", ["develop", "main", "", "-x", "a:b", "a/../b"])
def test_no_permanent_or_unsafe_ref_is_ever_deletable_or_rebasable(tmp_path, branch):
    config = cfg(tmp_path)
    assert not Reconcile.deletable(branch, config)
    assert not Reconcile.rebasable(branch, config)


def test_a_fork_branch_is_never_deletable(tmp_path):
    assert not Reconcile.deletable("feature", cfg(tmp_path), fork=True)
    assert Reconcile.deletable("feature", cfg(tmp_path))


def test_a_configured_permanent_branch_is_protected_under_its_own_name(tmp_path):
    config = GhConfig(root=tmp_path, integration_branch="trunk", release_branch="ship")
    assert not Reconcile.deletable("trunk", config)
    assert not Reconcile.deletable("ship", config)
    # The literal defaults stay denied independently, as defence in depth.
    assert not Reconcile.deletable("develop", config)
    assert not Reconcile.deletable("main", config)


def test_a_fully_duplicated_branch_is_closed_and_deleted(tmp_path):
    decision = Reconcile.decide(facts(unique_commits=0), cfg(tmp_path))
    assert decision.action == Reconcile.CLOSE
    assert decision.delete_branch
    assert "already upstream by patch identity" in decision.reason
    assert "deleted its branch" in decision.describe()


def test_deletion_and_closing_are_each_independently_configurable(tmp_path):
    kept = Reconcile.decide(facts(unique_commits=0), cfg(tmp_path, delete_duplicate_branches=False))
    assert kept.action == Reconcile.CLOSE and not kept.delete_branch
    assert "deleted its branch" not in kept.describe()

    left = Reconcile.decide(facts(unique_commits=0), cfg(tmp_path, close_duplicates=False))
    assert left.action == Reconcile.LEAVE and "disabled" in left.reason


def test_an_automation_branch_with_real_work_is_rebased(tmp_path):
    decision = Reconcile.decide(facts(unique_commits=2), cfg(tmp_path))
    assert decision.action == Reconcile.REBASE
    assert "2 unique commit(s)" in decision.reason


def test_a_contributor_branch_is_never_rewritten_only_merged_or_left(tmp_path):
    """Whatever else happens, a human's history is never rearranged underneath them."""
    config = GhConfig(
        root=tmp_path, branch_sync=BranchSyncConfig(update_contributor_branches=False)
    )
    decision = Reconcile.decide(facts(branch="feature/mine", unique_commits=1), config)
    assert decision.action == Reconcile.LEAVE and decision.notify
    assert "left for its author" in decision.reason

    quiet = Reconcile.decide(
        facts(branch="feature/mine"),
        GhConfig(
            root=tmp_path,
            realign=RealignConfig(notify_contributor_branches=False),
            branch_sync=BranchSyncConfig(update_contributor_branches=False),
        ),
    )
    assert quiet.action == Reconcile.LEAVE and not quiet.notify
    # No contributor branch reaches a rewriting action under any configuration.
    for policy in (cfg(tmp_path), config):
        assert Reconcile.decide(facts(branch="feature/mine"), policy).action != Reconcile.REBASE


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"branch": "develop"}, "permanent and unsafe"),
        ({"branch": "-hostile"}, "permanent and unsafe"),
    ],
)
def test_untouchable_branches_are_left_regardless_of_their_contents(tmp_path, changes, reason):
    decision = Reconcile.decide(facts(unique_commits=0, **changes), cfg(tmp_path))
    assert decision.action == Reconcile.LEAVE and reason in decision.reason


def test_a_fork_may_be_moved_forward_but_never_rewritten(tmp_path):
    """The whole fork invariant in one place: forward-merge yes, rewrite never.

    `update-branch` is GitHub's own button and only succeeds where the contributor left
    maintainer edits enabled, so it carries their consent. Rebasing, closing, and deleting
    someone else's fork must stay unreachable under every configuration and every content.
    """
    behind = Reconcile.decide(facts(fork=True, behind=True), cfg(tmp_path))
    assert behind.action == Reconcile.UPDATE and not behind.delete_branch

    current = Reconcile.decide(facts(fork=True, behind=False), cfg(tmp_path))
    assert current.action == Reconcile.LEAVE

    for policy in (
        cfg(tmp_path),
        cfg(tmp_path, close_duplicates=True, delete_duplicate_branches=True),
        GhConfig(root=tmp_path, branch_sync=BranchSyncConfig(update_contributor_branches=False)),
    ):
        for content in (0, 1, 5):
            decision = Reconcile.decide(facts(fork=True, unique_commits=content), policy)
            assert decision.action in {Reconcile.UPDATE, Reconcile.LEAVE}
            assert not decision.delete_branch
    assert not Reconcile.deletable("anything", cfg(tmp_path), fork=True)
    assert not Reconcile.rebasable("anything", cfg(tmp_path), fork=True)


def test_reconciliation_can_be_switched_off_entirely(tmp_path):
    assert (
        Reconcile.decide(facts(), cfg(tmp_path, reconcile_branches=False)).action == Reconcile.LEAVE
    )
    assert Reconcile.reconcile(cfg(tmp_path, reconcile_branches=False)) == []


def test_prefixes_decide_what_counts_as_automation_owned(tmp_path):
    config = cfg(tmp_path, automation_prefixes=("bots/", "vibey-gh/"))
    assert Reconcile.automation_owned("bots/x", config)
    assert Reconcile.automation_owned("vibey-gh/issue/1", config)
    assert not Reconcile.automation_owned("feature/x", config)


def test_a_contributor_branch_that_is_behind_is_merged_forward_not_rewritten(tmp_path):
    """GitHub's own "Update branch" semantics: a merge, never a rewrite of their history."""
    decision = Reconcile.decide(facts(branch="feature/mine", behind=True), cfg(tmp_path))
    assert decision.action == Reconcile.UPDATE
    assert "merging the integration branch forward" in decision.reason

    current = Reconcile.decide(facts(branch="feature/mine", behind=False), cfg(tmp_path))
    assert current.action == Reconcile.LEAVE and not current.notify

    off = Reconcile.decide(
        facts(branch="feature/mine", behind=True),
        GhConfig(
            root=tmp_path,
            branch_sync=BranchSyncConfig(update_contributor_branches=False),
        ),
    )
    assert off.action == Reconcile.LEAVE and off.notify


def test_an_automation_branch_already_current_is_left_alone(tmp_path):
    assert Reconcile.decide(facts(behind=False), cfg(tmp_path)).action == Reconcile.LEAVE
    assert Reconcile.decide(facts(behind=True), cfg(tmp_path)).action == Reconcile.REBASE


# -------------------------------------------------------------------------- git


def test_patch_identity_decides_what_counts_as_unique(tmp_path, monkeypatch):
    config = cfg(tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(out="+ aaa\n- bbb\n+ ccc\n"))
    assert Reconcile.unique_commits(config, "topic") == 2

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(out="- bbb\n"))
    assert Reconcile.unique_commits(config, "topic") == 0

    # An unreadable ref must never be reported as "nothing unique", which would close a PR.
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(1, err="bad ref"))
    assert Reconcile.unique_commits(config, "topic") == 1


def test_measure_only_runs_git_for_branches_that_could_be_acted_on(tmp_path, monkeypatch):
    config = cfg(tmp_path)
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: 5)
    monkeypatch.setattr(Reconcile, "is_behind", lambda c, b: True)
    assert Reconcile.measure(config, facts()).unique_commits == 5
    for skipped in (facts(branch="develop"), facts(branch="-x")):
        assert Reconcile.measure(config, skipped) is skipped
    # A fork's ref is not in this repository, so neither Git question can be asked of it.
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: pytest.fail("no git on a fork"))
    monkeypatch.setattr(Reconcile, "is_behind", lambda c, b: pytest.fail("no git on a fork"))
    measured = Reconcile.measure(config, facts(fork=True))
    assert measured.fork and measured.behind and measured.unique_commits == 1


def test_rebase_replays_a_branch_and_refuses_to_force_over_newer_work(tmp_path, monkeypatch):
    config = cfg(tmp_path)
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["git", "rev-parse"]:
            remote = any(str(a).startswith("origin/") for a in args)
            return completed(out=("old\n" if remote else "new\n"))
        return completed()

    monkeypatch.setattr(subprocess, "run", run)
    changed, detail = Reconcile.rebase_branch(config, "vibey-gh/issue/1")
    assert changed and "onto the new tip" in detail
    pushed = next(c for c in calls if c[:2] == ["git", "push"])
    assert "--force-with-lease=refs/heads/vibey-gh/issue/1:old" in pushed
    assert "HEAD:refs/heads/vibey-gh/issue/1" in pushed
    assert not any("--delete" in " ".join(c) for c in calls)


@pytest.mark.parametrize("branch", ["develop", "main", "-x", "a:b"])
def test_rebase_refuses_a_protected_or_unsafe_branch(tmp_path, branch):
    with pytest.raises(ValueError, match="refusing to rebase"):
        Reconcile.rebase_branch(cfg(tmp_path), branch)


@pytest.mark.parametrize("branch", ["develop", "main", "-x", "a:b"])
def test_delete_refuses_a_protected_or_unsafe_branch(tmp_path, branch):
    with pytest.raises(ValueError, match="refusing to delete"):
        Reconcile.delete_branch(cfg(tmp_path), branch)


def test_rebase_reports_every_way_it_can_decline(tmp_path, monkeypatch):
    config = cfg(tmp_path)

    def responder(**outcomes):
        def run(args, **kwargs):
            if args[:2] == ["git", "rev-parse"]:
                return completed(out=outcomes.get("rev", "old") + "\n")
            for key in ("checkout", "rebase", "push"):
                if args[1] == key and outcomes.get(key):
                    return completed(1, err="boom")
            return completed()

        return run

    monkeypatch.setattr(subprocess, "run", responder(rev=""))
    assert Reconcile.rebase_branch(config, "vibey-gh/a") == (False, "branch no longer exists")

    monkeypatch.setattr(subprocess, "run", responder(checkout=True))
    assert Reconcile.rebase_branch(config, "vibey-gh/a")[1] == "could not check the branch out"

    monkeypatch.setattr(subprocess, "run", responder(rebase=True))
    assert "conflicted" in Reconcile.rebase_branch(config, "vibey-gh/a")[1]

    # Identical before and after means the branch was already current.
    monkeypatch.setattr(subprocess, "run", responder())
    assert Reconcile.rebase_branch(config, "vibey-gh/a") == (False, "already on the current tip")

    def diverged(args, **kwargs):
        if args[:2] == ["git", "rev-parse"]:
            return completed(out=("old\n" if "origin/" in " ".join(args) else "new\n"))
        return completed(1, err="stale") if args[1] == "push" else completed()

    monkeypatch.setattr(subprocess, "run", diverged)
    assert "push refused" in Reconcile.rebase_branch(config, "vibey-gh/a")[1]


def test_behind_is_ancestry_of_the_integration_tip(tmp_path, monkeypatch):
    config = cfg(tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(0))
    assert Reconcile.is_behind(config, "topic") is False
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(1))
    assert Reconcile.is_behind(config, "topic") is True


def test_update_branch_uses_githubs_own_endpoint_and_reports_refusals(
    tmp_path, monkeypatch, fake_gh
):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    update = "api repos/o/r/pulls/12/update-branch --method PUT"
    fake_gh.script({update: {}})
    applied, detail = Reconcile.update_branch(cfg(tmp_path), 12, forge=forge)
    assert applied and "merged the base forward" in detail
    expected = [{"argv": update.split(), "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected

    # A refusal must say why: "not applied, no detail" is how two branches sat stuck.
    fake_gh.script({update: {"err": "gh: merge conflict (HTTP 422)\n", "code": 1}})
    applied, detail = Reconcile.update_branch(cfg(tmp_path), 12, forge=forge)
    assert not applied and "422" in detail


def test_a_branch_github_refuses_is_merged_forward_locally(tmp_path, monkeypatch):
    """GitHub computes mergeability without this repository's merge drivers, so it calls a
    branch conflicting that merges cleanly here. The fallback is a merge, never a rewrite."""
    config = cfg(tmp_path)
    calls: list = []

    def run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["git", "rev-parse"]:
            remote = any(str(a).startswith("origin/") for a in args)
            return completed(out=("old\n" if remote else "new\n"))
        return completed()

    monkeypatch.setattr(subprocess, "run", run)
    applied, detail = Reconcile.merge_forward(config, "feature/theirs")
    assert applied and "merged develop forward" in detail
    pushed = next(c for c in calls if c[:2] == ["git", "push"])
    assert "HEAD:refs/heads/feature/theirs" in pushed
    # Scoped to the push on purpose. The cleanup below force-removes a WORKTREE, which
    # is not history: the claim being made is that nobody's commits are rewritten, and
    # a blanket search for "force" would pass or fail on the wrong command.
    assert not any(flag.startswith("--force") for flag in pushed), "a merge never rewrites history"
    # The work happens somewhere disposable, so an operator's own checkout keeps its
    # branch and its uncommitted work while the train runs.
    assert not any(c[:3] == ["git", "checkout", "--detach"] for c in calls)
    added = next(c for c in calls if c[:3] == ["git", "worktree", "add"])
    removed = next(c for c in calls if c[:3] == ["git", "worktree", "remove"])
    assert added[-1] == "old" and "--detach" in added
    assert "--force" in removed


def test_the_scratch_worktree_is_removed_even_when_the_merge_never_runs(tmp_path, monkeypatch):
    """The cleanup is in a `finally` because every failure path returns early. A worktree
    left registered makes the NEXT run fail at `worktree add`, which would turn one
    conflicted branch into a train that can no longer restack anything."""
    config = cfg(tmp_path)
    for failing in ("merge", "push"):
        calls: list = []

        # Both loop variables are bound as defaults, not closed over: `calls` is rebound
        # each iteration too, and a closure captures the NAME (ruff B023).
        def run(args, _failing=failing, _calls=calls, **kwargs):
            _calls.append(args)
            if args[:2] == ["git", "rev-parse"]:
                return completed(out=("old\n" if "origin/" in " ".join(args) else "new\n"))
            if args[1] == _failing:
                return completed(1, err="boom")
            return completed()

        monkeypatch.setattr(subprocess, "run", run)
        applied, _ = Reconcile.merge_forward(config, "feature/x")
        assert not applied
        assert any(c[:3] == ["git", "worktree", "remove"] for c in calls), failing


def test_merging_forward_reports_every_way_it_can_decline(tmp_path, monkeypatch):
    config = cfg(tmp_path)

    def responder(**outcomes):
        def run(args, **kwargs):
            if args[:2] == ["git", "rev-parse"]:
                return completed(out=outcomes.get("rev", "old") + "\n")
            for key in ("worktree", "merge", "push"):
                if args[1] == key and outcomes.get(key):
                    return completed(1, err="boom")
            return completed()

        return run

    monkeypatch.setattr(subprocess, "run", responder(rev=""))
    assert Reconcile.merge_forward(config, "feature/x") == (False, "branch no longer exists")

    monkeypatch.setattr(subprocess, "run", responder(worktree=True))
    assert Reconcile.merge_forward(config, "feature/x")[1] == "could not check the branch out"

    monkeypatch.setattr(subprocess, "run", responder(merge=True))
    assert "conflicted" in Reconcile.merge_forward(config, "feature/x")[1]

    # Identical before and after means the base was already in the branch.
    monkeypatch.setattr(subprocess, "run", responder())
    assert Reconcile.merge_forward(config, "feature/x") == (False, "already current")

    def diverged(args, **kwargs):
        if args[:2] == ["git", "rev-parse"]:
            return completed(out=("old\n" if "origin/" in " ".join(args) else "new\n"))
        return completed(1, err="stale") if args[1] == "push" else completed()

    monkeypatch.setattr(subprocess, "run", diverged)
    assert "push refused" in Reconcile.merge_forward(config, "feature/x")[1]


@pytest.mark.parametrize("branch", ["develop", "main", "-x", "a:b"])
def test_merging_forward_refuses_a_protected_or_unsafe_branch(tmp_path, branch):
    with pytest.raises(ValueError, match="refusing to merge into"):
        Reconcile.merge_forward(cfg(tmp_path), branch)


# ------------------------------------------------------------------- gh adapters


def test_open_pull_requests_reads_branch_ownership(monkeypatch, tmp_path, fake_gh):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    fields = "number,headRefName,isCrossRepository"
    listing = f"pr list --repo o/r --state open --limit 100 --json {fields}"
    rows = [
        {"number": 1, "headRefName": "vibey-gh/issue/1", "isCrossRepository": False},
        {"number": 2, "headRefName": "theirs", "isCrossRepository": True},
    ]
    fake_gh.script({listing: {"out": json.dumps(rows)}})
    listed = Reconcile.open_pull_requests(cfg(tmp_path), forge=forge)
    assert [(f.number, f.fork) for f in listed] == [(1, False), (2, True)]
    expected = [{"argv": listing.split(), "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected

    fake_gh.script({listing: {"out": "null"}})
    assert Reconcile.open_pull_requests(cfg(tmp_path), forge=forge) == []


def test_closing_explains_itself_before_it_closes(monkeypatch, tmp_path, fake_gh):
    monkeypatch.setenv("GH_REPO", "o/r")
    # Neither call is scripted. `close_pull_request` ignores both results, as it always
    # has, so the fake's refusal changes nothing, and the fake still records each argv.
    decision = Decision(3, "b", Reconcile.CLOSE, "why")
    Reconcile.close_pull_request(cfg(tmp_path), decision, forge=GitHubForge(root=tmp_path))
    comment, close = fake_gh.invocations()
    assert comment["argv"][:6] == ["pr", "comment", "3", "--repo", "o/r", "--body"]
    body = comment["argv"][6]
    assert "already on" in body and "nothing is lost" in body
    assert close["argv"] == ["pr", "close", "3", "--repo", "o/r"]
    assert comment["cwd"] == close["cwd"] == str(tmp_path.resolve())


def test_a_contributor_is_told_how_to_recover_their_own_branch(monkeypatch, tmp_path, fake_gh):
    monkeypatch.setenv("GH_REPO", "o/r")
    decision = Decision(4, "feature/x", Reconcile.LEAVE, "why", notify=True)
    Reconcile.notify(cfg(tmp_path), decision, forge=GitHubForge(root=tmp_path))
    (comment,) = fake_gh.invocations()
    assert comment["argv"][:6] == ["pr", "comment", "4", "--repo", "o/r", "--body"]
    body = comment["argv"][6]
    assert "git rebase origin/develop" in body
    assert "left the branch untouched" in body


def test_delete_branch_reports_whether_github_accepted_it(monkeypatch, tmp_path, fake_gh):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    delete = "api repos/o/r/git/refs/heads/vibey-gh/issue/1 --method DELETE"
    fake_gh.script({delete: {}})
    assert Reconcile.delete_branch(cfg(tmp_path), "vibey-gh/issue/1", forge=forge) is True
    assert fake_gh.calls() == [delete]
    fake_gh.script({})
    assert Reconcile.delete_branch(cfg(tmp_path), "vibey-gh/issue/1", forge=forge) is False


# ----------------------------------------------------------------- orchestration


def test_reconcile_applies_one_action_per_pull_request(monkeypatch, tmp_path):
    config = cfg(tmp_path)
    counts = {
        "vibey-gh/issue/dup": 0,
        "vibey-gh/issue/work": 2,
        "feature/theirs": 1,
        "theirs": 1,
        "vibey-gh/issue/current": 1,
    }
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: counts[b])
    monkeypatch.setattr(Reconcile, "is_behind", lambda c, b: b != "vibey-gh/issue/current")
    done: list[str] = []
    monkeypatch.setattr(
        Reconcile, "rebase_branch", lambda c, b: done.append(f"rebase {b}") or (True, "ok")
    )
    requests = (
        ChangeRequest(1, "vibey-gh/issue/dup", "", ""),
        ChangeRequest(2, "vibey-gh/issue/work", "", ""),
        ChangeRequest(3, "feature/theirs", "", ""),
        ChangeRequest(4, "theirs", "", "", cross_repository=True),
        ChangeRequest(5, "vibey-gh/issue/current", "", ""),
    )
    forge = RecordingForge(
        open_change_request_branches=(requests, ""),
        update_change_request_branch=lambda n: (done.append(f"update #{n}") or True, ""),
        comment_on_change_request=(True, ""),
        close_change_request=lambda n: (done.append(f"close #{n}") or True, ""),
        delete_branch=lambda b: (done.append(f"delete {b}") or True, ""),
    )

    outcomes = Reconcile.reconcile(config, forge=forge)
    assert [o["action"] for o in outcomes] == [
        Reconcile.CLOSE,
        Reconcile.REBASE,
        Reconcile.UPDATE,
        Reconcile.UPDATE,
        Reconcile.LEAVE,
    ]
    assert done == [
        "close #1",
        "delete vibey-gh/issue/dup",
        "rebase vibey-gh/issue/work",
        "update #3",
        "update #4",
    ]
    assert outcomes[0]["deleted"] is True
    assert outcomes[1]["applied"] is True and outcomes[1]["detail"] == "ok"
    assert outcomes[2]["applied"] is True
    # The fork was moved forward by merge, never rewritten.
    assert outcomes[3]["applied"] is True and not outcomes[3]["delete_branch"]
    # A branch already on the tip is reported and otherwise untouched.
    assert "applied" not in outcomes[4] and "notified" not in outcomes[4]
    assert "already current" in outcomes[4]["reason"]


def test_a_closed_duplicate_keeps_its_branch_when_deletion_is_disabled(monkeypatch, tmp_path):
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: 0)
    forge = RecordingForge(
        open_change_request_branches=((ChangeRequest(1, "vibey-gh/a", "", ""),), ""),
        comment_on_change_request=(True, ""),
        close_change_request=(True, ""),
    )
    outcome = Reconcile.reconcile(cfg(tmp_path, delete_duplicate_branches=False), forge=forge)[0]
    assert outcome["action"] == Reconcile.CLOSE and outcome["applied"] is True
    assert "deleted" not in outcome


def test_a_contributor_is_notified_when_updating_their_branch_is_disabled(monkeypatch, tmp_path):
    config = GhConfig(
        root=tmp_path, branch_sync=BranchSyncConfig(update_contributor_branches=False)
    )
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: 1)
    monkeypatch.setattr(Reconcile, "is_behind", lambda c, b: True)
    told: list = []
    forge = RecordingForge(
        open_change_request_branches=((ChangeRequest(3, "feature/theirs", "", ""),), ""),
        comment_on_change_request=lambda n, body: (told.append(n) or True, ""),
    )
    outcome = Reconcile.reconcile(config, forge=forge)[0]
    assert outcome["action"] == Reconcile.LEAVE and outcome["notified"] is True
    assert told == [3]


def test_a_branch_github_refuses_falls_back_to_a_local_merge(monkeypatch, tmp_path):
    """The refusal is the normal case for the branches that most need updating."""
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: 1)
    monkeypatch.setattr(Reconcile, "is_behind", lambda c, b: True)
    forge = RecordingForge(
        open_change_request_branches=((ChangeRequest(3, "feature/theirs", "", ""),), ""),
        update_change_request_branch=(False, "merge conflict (HTTP 422)"),
    )
    done: list = []
    monkeypatch.setattr(
        Reconcile,
        "merge_forward",
        lambda c, b: (done.append(b) or True, "merged develop forward as abc1234"),
    )
    outcome = Reconcile.reconcile(cfg(tmp_path), forge=forge)[0]
    assert done == ["feature/theirs"], "the local merge must be attempted"
    assert outcome["applied"] is True
    assert "merged develop forward" in outcome["detail"]


def test_a_fork_github_refuses_is_never_merged_locally(monkeypatch, tmp_path):
    """A fork's branch is not this repository's to write to, whatever GitHub answered."""
    fork = ChangeRequest(4, "theirs", "", "", cross_repository=True)
    forge = RecordingForge(
        open_change_request_branches=((fork,), ""),
        update_change_request_branch=(False, "refused"),
    )
    monkeypatch.setattr(
        Reconcile, "merge_forward", lambda c, b: pytest.fail("a fork is never written to locally")
    )
    outcome = Reconcile.reconcile(cfg(tmp_path), forge=forge)[0]
    assert outcome["applied"] is False and outcome["detail"] == "refused"


def test_a_dry_run_decides_without_touching_anything(monkeypatch, tmp_path):
    monkeypatch.setattr(Reconcile, "unique_commits", lambda c, b: 0)

    def exploded(*a, **k):
        pytest.fail("dry run must not mutate")

    monkeypatch.setattr(Reconcile, "rebase_branch", exploded)
    forge = RecordingForge(
        open_change_request_branches=((ChangeRequest(1, "vibey-gh/a", "", ""),), ""),
    )
    outcomes = Reconcile.reconcile(cfg(tmp_path), dry_run=True, forge=forge)
    assert outcomes[0]["action"] == Reconcile.CLOSE and "applied" not in outcomes[0]


def test_a_realign_stands_even_when_reconciliation_cannot_reach_github(monkeypatch, tmp_path):
    """The realign has already happened; a follow-up that needs credentials this context
    lacks must not report it as failed and leave the caller thinking it never converged."""
    from vibey.infrastructure.gh import reconcile
    from vibey.infrastructure.gh.services.realign import Realign

    def run(args, **kwargs):
        if args[:2] == ["git", "rev-parse"]:
            return completed(out=("dev\n" if args[-1].endswith("develop") else "rel\n"))
        return completed()

    monkeypatch.setattr(subprocess, "run", run)

    def unreachable(cfg):
        raise RuntimeError("gh repo view: no credentials in this context")

    monkeypatch.setattr(reconcile, "reconcile", unreachable)
    changed, message = Realign.realign(cfg(tmp_path))
    assert changed, "the realign itself succeeded and must be reported as such"
    assert "realigned to main" in message
    assert "branches were not reconciled" in message
    assert "no credentials" in message


def test_realign_reconciles_the_branches_its_rewrite_stranded(monkeypatch, tmp_path):
    from vibey.infrastructure.gh import reconcile
    from vibey.infrastructure.gh.services.realign import Realign

    config = cfg(tmp_path)

    # `realign` only pushes when the two branches differ but their trees are identical.
    def run(args, **kwargs):
        if args[:2] == ["git", "rev-parse"]:
            return completed(out=("dev\n" if args[-1].endswith("develop") else "rel\n"))
        return completed()

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(
        reconcile,
        "reconcile",
        lambda c: [{"pr": 9, "branch": "vibey-gh/issue/x", "action": Reconcile.CLOSE}],
    )
    changed, message = Realign.realign(config)
    assert changed
    assert "realigned to main" in message
    assert "9 (vibey-gh/issue/x): close" in message


def test_reconcile_binds_once_per_call_and_speaks_neutral_verbs(tmp_path):
    config = cfg(tmp_path)
    forge = RecordingForge(
        open_change_request_branches=((ChangeRequest(1, "vibey-gh/issue/dup", "", ""),), ""),
        update_change_request_branch=(True, ""),
        comment_on_change_request=(True, ""),
        close_change_request=(True, ""),
        delete_branch=(True, ""),
    )
    closing = Decision(1, "vibey-gh/issue/dup", Reconcile.CLOSE, "why")
    telling = Decision(4, "feature/x", Reconcile.LEAVE, "why", notify=True)
    Reconcile.open_pull_requests(config, forge=forge)
    Reconcile.update_branch(config, 3, forge=forge)
    Reconcile.close_pull_request(config, closing, forge=forge)
    Reconcile.notify(config, telling, forge=forge)
    assert Reconcile.delete_branch(config, "vibey-gh/issue/dup", forge=forge) is True
    seen = [call[:2] for call in forge.calls if call[0] != "repository_name"]
    bind = ("for_repository", "o/r")
    expected = [
        bind,
        ("open_change_request_branches", ("limit", 100)),
        bind,
        ("update_change_request_branch", 3),
        bind,
        ("comment_on_change_request", 1),
        ("close_change_request", 1),
        bind,
        ("comment_on_change_request", 4),
        bind,
        ("delete_branch", "vibey-gh/issue/dup"),
    ]
    assert seen == expected


def test_a_forge_that_cannot_name_the_repository_is_an_error(tmp_path):
    config = cfg(tmp_path)
    forge = RecordingForge(repository_name=("", "no repository"))
    assert Reconcile.update_branch(config, 3, forge=forge) == (False, "no repository")
    closing = Decision(1, "vibey-gh/a", Reconcile.CLOSE, "why")
    telling = Decision(4, "feature/x", Reconcile.LEAVE, "why", notify=True)
    for attempt in (
        lambda: Reconcile.open_pull_requests(config, forge=forge),
        lambda: Reconcile.close_pull_request(config, closing, forge=forge),
        lambda: Reconcile.notify(config, telling, forge=forge),
        lambda: Reconcile.delete_branch(config, "vibey-gh/a", forge=forge),
    ):
        with pytest.raises(RuntimeError, match="no repository"):
            attempt()
    assert not any(call[0] == "for_repository" for call in forge.calls)

    refused = RecordingForge(open_change_request_branches=((), "the forge is down"))
    with pytest.raises(RuntimeError, match="the forge is down"):
        Reconcile.open_pull_requests(config, forge=refused)


def test_update_branch_says_the_forge_merged_it(tmp_path):
    merged = RecordingForge(update_change_request_branch=(True, ""))
    wanted = (True, "the forge merged the base forward")
    assert Reconcile.update_branch(cfg(tmp_path), 12, forge=merged) == wanted
    problem = (
        "gitlab does not support update_change_request_branch: GitLab can only rebase a "
        "merge request's source branch server-side, which rewrites it"
    )
    refused = RecordingForge(update_change_request_branch=(False, problem))
    assert Reconcile.update_branch(cfg(tmp_path), 12, forge=refused) == (False, problem)
