# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The merge train reaches the forge only through `ForgeAdapterInterface` (#339)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.protected_paths_guard import ProtectedPathsGuard
from vibey.infrastructure.gh.services.verdict import Verdict


def config(**over: Any) -> GhConfig:
    values: dict[str, Any] = {
        "root": Path.cwd(),
        "owner": "theowner",
        "trusted_authors": ("theowner",),
        "protected_paths": ("tests/live/**",),
        "platform": PlatformConfig(kind="github"),
    }
    return GhConfig(**{**values, **over})


def held(number: int = 7) -> Verdict:
    return Verdict(number, "their work", "outsider", "needs review", held_for_review=True)


def test_the_train_reads_facts_checks_and_paths_through_the_forge():
    forge = RecordingForge(
        change_request_facts=({"number": 7, "headRefOid": "abc", "statusCheckRollup": []}, ""),
        get_check_results=(
            (
                CheckResult(Verdict.GATES[0], "abc", "success"),
                CheckResult(Verdict.GATES[1], "abc", "success"),
                CheckResult("other", "abc", "success"),
            ),
            "",
        ),
        changed_paths=((("a.py",), 1), ""),
    )
    pr = Verdict.pull_request(7, config(), forge=forge)
    assert [c["name"] for c in pr["statusCheckRollup"]] == list(Verdict.GATES)
    assert pr[ProtectedPathsGuard.CHANGED_PATHS_KEY] == ["a.py"]
    assert pr[ProtectedPathsGuard.LISTED_FILES_KEY] == 1
    assert forge.calls == [
        ("change_request_facts", 7),
        ("get_check_results", "abc"),
        ("changed_paths", 7),
    ]


@pytest.mark.parametrize(
    "answers",
    [
        {"change_request_facts": (None, "forgejo could not answer")},
        {
            "change_request_facts": ({"headRefOid": "abc"}, ""),
            "get_check_results": ((), "forgejo could not answer"),
        },
    ],
)
def test_a_forge_that_cannot_answer_about_a_pull_request_stops_the_train(answers):
    with pytest.raises(RuntimeError, match="could not answer"):
        Verdict.pull_request(7, forge=RecordingForge(**answers))


def test_a_forge_that_cannot_list_stops_the_train():
    forge = RecordingForge(open_change_request_numbers=((), "forgejo could not list"))
    with pytest.raises(RuntimeError, match="could not list"):
        Verdict.open_pull_requests(config(), forge=forge)


def test_the_listing_reaches_every_lookup():
    forge = RecordingForge(
        open_change_request_numbers=((3,), ""),
        change_request_facts=lambda n: ({"number": n}, ""),
        changed_paths=(None, "no listing"),
    )
    cfg = config(integration_branch="develop")
    [pr] = Verdict.open_pull_requests(cfg, forge=forge)
    assert ProtectedPathsGuard.CHANGED_PATHS_KEY not in pr
    assert ("open_change_request_numbers", ("base", "develop")) in forge.calls
    assert ("changed_paths", 3) in forge.calls
    Verdict.open_pull_requests(cfg, number=9, forge=forge)
    assert ("changed_paths", 9) in forge.calls


def test_merge_without_admin_fallback_never_asks_for_a_bypass():
    forge = RecordingForge(merge_change_request=(False, "review required\nby the ruleset"))
    assert Verdict.merge(5, forge=forge) == (False, False, "review required by the ruleset")
    assert forge.calls == [("merge_change_request", 5, ("commit_body", None), ("method", "squash"))]


def test_merge_with_admin_fallback_reports_the_second_problem():
    def answer(number: int, **kwargs: Any) -> tuple[bool, str]:
        return (False, "second refusal" if kwargs.get("bypass_rules") else "first refusal")

    forge = RecordingForge(merge_change_request=answer)
    assert Verdict.merge(5, "rebase", "body", admin_fallback=True, forge=forge) == (
        False,
        True,
        "second refusal",
    )
    assert [c[2:] for c in forge.calls] == [
        (("commit_body", None), ("method", "rebase")),
        (("bypass_rules", True), ("commit_body", None), ("method", "rebase")),
    ]


def test_a_refusal_with_no_words_is_still_named():
    forge = RecordingForge(merge_change_request=(False, ""))
    assert Verdict.merge(5, forge=forge)[2] == "the forge refused the merge"


def test_an_open_pull_request_after_merge_is_queued_not_merged():
    forge = RecordingForge(
        merge_change_request=(True, ""), change_request_facts=({"state": "OPEN"}, "")
    )
    merged, bypassed, error = Verdict.merge(5, "squash", "trailer", forge=forge)
    assert (merged, bypassed) == (False, False)
    assert "OPEN" in error and "auto-merge" in error
    assert forge.calls[0] == (
        "merge_change_request",
        5,
        ("commit_body", "trailer"),
        ("method", "squash"),
    )


@pytest.mark.parametrize("facts", [(None, "rate limited"), ({}, ""), ({"state": ""}, "")])
def test_a_merge_whose_state_cannot_be_read_is_not_a_merge(facts):
    forge = RecordingForge(merge_change_request=(True, ""), change_request_facts=facts)
    merged, _bypassed, error = Verdict.merge(5, forge=forge)
    assert merged is False
    assert "could not confirm #5 merged" in error


@pytest.mark.parametrize("merged", [True, False])
def test_deleting_the_head_branch_goes_through_the_forge(merged):
    forge = RecordingForge(delete_branch=(merged, "" if merged else "gone"))
    assert Verdict.delete_head_branch({"headRefName": "feat/x"}, forge=forge) is merged
    assert forge.calls == [("delete_branch", "feat/x")]


def test_hold_creates_a_missing_label_and_mentions_the_owner_once():
    attempts: list[str] = []

    def add(number: int, label: str) -> tuple[bool, str]:
        attempts.append(label)
        return (len(attempts) > 1, "" if len(attempts) > 1 else "no such label")

    forge = RecordingForge(
        add_label=add,
        create_label=(True, ""),
        change_request_comment_bodies=(("unrelated",), ""),
        comment_on_change_request=(True, ""),
    )
    Verdict.hold_for_review(held(), config(), forge=forge)
    assert attempts == ["needs-human-review", "needs-human-review"]
    assert (
        "create_label",
        "needs-human-review",
        ("colour", "D93F0B"),
        ("description", "Outside contribution awaiting the code owner"),
        ("update_existing", False),
    ) in forge.calls
    [comment] = [c for c in forge.calls if c[0] == "comment_on_change_request"]
    assert "@theowner" in comment[2] and "awaiting your review" in comment[2]

    again = RecordingForge(
        add_label=(True, ""),
        change_request_comment_bodies=((comment[2],), ""),
    )
    Verdict.hold_for_review(held(), config(), forge=again)
    assert not [c for c in again.calls if c[0] == "comment_on_change_request"]


def test_a_forgejo_shaped_forge_runs_the_same_train():
    facts = ForgejoFacts().change_request(
        {
            "number": 4,
            "title": "t",
            "state": "open",
            "user": {"login": "theowner"},
            "mergeable": True,
            "head": {"sha": "abc", "ref": "feat/x", "repo_id": 1},
            "base": {"ref": "develop", "repo_id": 1},
        },
        [{"context": gate, "status": "success"} for gate in Verdict.GATES],
        [],
    )
    forge = RecordingForge(change_request_facts=(facts, ""))
    cfg = config(protected_paths=())
    assert Verdict.judge(Verdict.pull_request(4, cfg, forge=forge), cfg).ready
