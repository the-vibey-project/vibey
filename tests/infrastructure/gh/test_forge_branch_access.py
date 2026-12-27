# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`branch_access`: what this identity may do to one branch, through each forge adapter (#782)."""

from __future__ import annotations

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.branch_access import BranchAccess
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

REPO = "api repos/o/r"
RULES = "api repos/o/r/rules/branches/develop"
PUSHER = {"admin": False, "maintain": False, "push": True, "triage": True, "pull": True}


def answering(value: object) -> dict[str, str]:
    return {"out": json.dumps(value)}


def github(tmp_path: Path, monkeypatch) -> GitHubForge:
    monkeypatch.setenv("GH_REPO", "o/r")
    return GitHubForge(root=tmp_path)


def test_github_reads_permissions_rules_and_each_rulesets_bypass(fake_gh, tmp_path, monkeypatch):
    rules = [{"type": "pull_request", "ruleset_id": 7}, {"type": "deletion", "ruleset_id": 7}]
    fake_gh.script(
        {
            REPO: answering({"permissions": PUSHER}),
            RULES: answering(rules),
            f"{REPO}/rulesets/7": answering({"id": 7, "current_user_can_bypass": "never"}),
        }
    )
    basis = (
        "GitHub: repository permissions pull, push, triage; 1 ruleset(s) govern develop;"
        " current_user_can_bypass: never"
    )
    found = github(tmp_path, monkeypatch).branch_access("develop")
    assert found == (BranchAccess("develop", True, True, False, basis, can_push=True), "")
    assert fake_gh.calls() == [REPO, RULES, f"{REPO}/rulesets/7"]


@pytest.mark.parametrize(
    ("second", "expected", "stated"),
    [
        ({"current_user_can_bypass": "exempt"}, True, "always, exempt"),
        ({"current_user_can_bypass": "never"}, False, "always, never"),
        ({}, None, "always, not stated"),
    ],
)
def test_github_bypass_needs_every_ruleset_to_allow_it(
    second, expected, stated, fake_gh, tmp_path, monkeypatch
):
    fake_gh.script(
        {
            REPO: answering({"permissions": PUSHER}),
            RULES: answering([{"ruleset_id": 9}, {"ruleset_id": 7}, "noise", {}]),
            f"{REPO}/rulesets/7": answering({"current_user_can_bypass": "always"}),
            f"{REPO}/rulesets/9": answering(second),
        }
    )
    access, problem = github(tmp_path, monkeypatch).branch_access("develop")
    assert problem == "" and access.can_bypass is expected
    assert access.basis.endswith(f"current_user_can_bypass: {stated}")


def test_github_with_no_rules_has_nothing_to_bypass(fake_gh, tmp_path, monkeypatch):
    fake_gh.script({REPO: answering({"permissions": {}}), RULES: answering([])})
    access, _ = github(tmp_path, monkeypatch).branch_access("develop")
    assert (access.can_merge, access.rules_apply, access.can_bypass) == (False, False, None)
    assert "permissions none; 0 ruleset(s)" in access.basis
    assert fake_gh.calls() == [REPO, RULES]


def test_github_without_stated_permissions_cannot_say_who_may_merge(fake_gh, tmp_path, monkeypatch):
    fake_gh.script({REPO: answering({}), RULES: answering([])})
    access, _ = github(tmp_path, monkeypatch).branch_access("develop")
    assert access.can_merge is None
    assert "repository permissions not stated" in access.basis


@pytest.mark.parametrize("failing", [REPO, RULES, f"{REPO}/rulesets/7"])
def test_github_failures_are_problems(failing, fake_gh, tmp_path, monkeypatch):
    script = {
        REPO: answering({}),
        RULES: answering([{"ruleset_id": 7}]),
        f"{REPO}/rulesets/7": answering({}),
    }
    script[failing] = {"code": 1, "err": "HTTP 403: forbidden"}
    fake_gh.script(script)
    access, problem = github(tmp_path, monkeypatch).branch_access("develop")
    assert access is None and "HTTP 403" in problem


def test_github_rules_that_are_not_a_list_are_a_problem(fake_gh, tmp_path, monkeypatch):
    fake_gh.script({REPO: answering({}), RULES: answering({})})
    assert github(tmp_path, monkeypatch).branch_access("develop") == (
        None,
        "`gh api repos/o/r/rules/branches/develop` did not answer a list",
    )


def test_github_without_a_repository_name_says_why(fake_gh, tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"code": 1, "err": "not a repository"}})
    access, problem = GitHubForge(root=tmp_path).branch_access("develop")
    assert access is None and "not a repository" in problem


def forgejo(tmp_path: Path, answer: tuple[object, str]) -> ForgejoForge:
    routed = RoutedTransport({"repos/o/r/branches/main": answer})
    return ForgejoForge(root=tmp_path, repository="o/r", transport=routed)


def test_forgejo_reads_the_branch_object(tmp_path):
    branch = {"name": "main", "protected": True, "user_can_merge": False}
    access, problem = forgejo(tmp_path, (branch, "")).branch_access("main")
    assert problem == ""
    assert (access.can_merge, access.rules_apply, access.can_bypass) == (False, True, None)
    assert "user_can_merge=False, protected=True" in access.basis


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (([], "Forgejo API error 404: Not Found"), ""),
        (([], "Forgejo transport failure: refused"), "Forgejo transport failure: refused"),
        (([], ""), "Forgejo answered no branch object for main"),
    ],
)
def test_forgejo_absent_branch_and_failures(answer, problem, tmp_path):
    assert forgejo(tmp_path, answer).branch_access("main") == (None, problem)


@pytest.mark.parametrize(("stated", "expected"), [(True, True), (False, None), (None, None)])
def test_forgejo_reads_only_a_yes_about_pushing(tmp_path, stated, expected):
    access, _ = forgejo(tmp_path, ({"user_can_push": stated}, "")).branch_access("main")
    assert access.can_push is expected


def test_forgejo_unstated_fields_stay_unknown(tmp_path):
    access, _ = forgejo(tmp_path, ({"name": "main"}, "")).branch_access("main")
    assert (access.can_merge, access.rules_apply, access.can_bypass) == (None, None, None)


@pytest.mark.parametrize(
    ("adapter", "problem"),
    [
        (
            GitLabForge,
            "gitlab does not support branch_access: GitLab states push access per branch,"
            " not whether this identity may merge into it",
        ),
        (
            BitbucketForge,
            "bitbucket does not support branch_access: Bitbucket states branch restrictions,"
            " not whether this identity may merge into a branch",
        ),
    ],
)
def test_a_forge_without_the_question_says_so(adapter, problem, tmp_path):
    assert adapter(root=tmp_path).branch_access("main") == (None, problem)


def test_branch_access_is_frozen():
    access = BranchAccess("b", None, None, None, "")
    with pytest.raises(FrozenInstanceError):
        access.branch = "c"  # type: ignore[misc]
