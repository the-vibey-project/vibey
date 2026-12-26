# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Branch rules through the forge adapter: what each forge can express, and what it refuses."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.forgejo_rules_profile import ForgejoRulesProfile
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.rulesets_config import RulesetsConfig
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.diff import Diff
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_branch_rules import ForgejoBranchRules
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.interfaces.forgejo_branch_rules_interface import (
    ForgejoBranchRulesInterface,
)
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig

PROTECTIONS = "repos/o/r/branch_protections"
REFUSED = "forgejo does not support branch rules: no equivalent for "


def expressible(**changes: Any) -> RulesetConfig:
    settings: dict[str, Any] = {
        "required_checks": ("PR evaluate / gate",),
        "required_approvals": 1,
        "require_linear_history": False,
        "require_conversation_resolution": False,
        "bypass_actors": (),
    }
    return RulesetConfig(**{**settings, **changes})


def forgejo(routes: dict[str, Any] | None = None) -> tuple[ForgejoForge, RoutedTransport]:
    transport = RoutedTransport(routes or {})
    return ForgejoForge(root=".", repository="o/r", transport=transport), transport


def test_forgejo_branch_rules_satisfy_their_interface():
    assert isinstance(ForgejoBranchRules(), ForgejoBranchRulesInterface)


@pytest.mark.parametrize(
    "policy",
    [
        expressible(),
        expressible(required_checks=(), require_signed_commits=True),
    ],
)
def test_forgejo_expressible_rules_round_trip_through_branch_protection(policy):
    document = Diff.build_ruleset("develop", policy)
    rules = ForgejoBranchRules()
    payload, problem = rules.protection(document)
    assert problem == "" and payload is not None
    assert payload["enable_push"] is False
    assert payload["enable_status_check"] is bool(policy.required_checks)
    read_back = rules.document(payload, document["name"], rules.branch(document))
    assert read_back["id"] == "develop"
    assert Diff.diff_ruleset(document, read_back).changed is False


@pytest.mark.parametrize(
    "change,item",
    [
        ({"target": "tag"}, "target 'tag'"),
        ({"enforcement": "disabled"}, "enforcement 'disabled'"),
        ({"bypass_actors": [{"actor_type": "DeployKey"}]}, "bypass_actors"),
        ({"conditions": {"ref_name": {"include": ["~ALL"], "exclude": []}}}, "conditions"),
        ({"conditions": None}, "conditions"),
        ({"rules": [{"type": "required_linear_history"}]}, "required_linear_history"),
        ({"rules": [{"type": "merge_queue"}]}, "merge_queue"),
        ({"rules": [{"type": "code_coverage"}]}, "code_coverage"),
        ({"rules": [{}]}, "None"),
        *(
            ({"rules": [{"type": "pull_request", "parameters": {name: value}}]}, name)
            for name, value in (
                ("require_code_owner_review", True),
                ("require_last_push_approval", True),
                ("required_review_thread_resolution", True),
                ("allowed_merge_methods", ["rebase"]),
            )
        ),
    ],
)
def test_forgejo_refuses_every_rule_it_cannot_express(change, item):
    document = {**Diff.build_ruleset("develop", expressible()), **change}
    assert ForgejoBranchRules().protection(document) == (None, REFUSED + item)


def test_forgejo_names_every_refused_item_in_order_without_a_request():
    forge, transport = forgejo()
    document = Diff.build_ruleset("develop", RulesetsConfig().integration)
    done, problem = forge.create_branch_rules(document)
    items = "bypass_actors, required_linear_history, required_review_thread_resolution"
    assert (done, problem) == (False, REFUSED + items)
    assert forge.update_branch_rules("develop", document) == (False, REFUSED + items)
    assert transport.calls == []


def test_forgejo_absent_protection_is_no_rules():
    path = f"{PROTECTIONS}/release%2Fone"
    forge, _ = forgejo({path: ([], "Forgejo API error 404: Not Found")})
    assert forge.branch_rules("vibey-gh: release/one", "release/one") == (None, "")
    forge, _ = forgejo({path: ([], "down")})
    assert forge.branch_rules("vibey-gh: release/one", "release/one") == (None, "down")
    forge, _ = forgejo({path: ([], "")})
    odd = "Forgejo answered a branch protection that is not an object"
    assert forge.branch_rules("vibey-gh: release/one", "release/one") == (None, odd)


def test_forgejo_reads_a_protection_as_a_ruleset_document():
    forge, _ = forgejo({f"{PROTECTIONS}/develop": ({"required_approvals": 2}, "")})
    document, problem = forge.branch_rules("vibey-gh: develop", "develop")
    assert problem == "" and document is not None
    assert (document["id"], document["name"]) == ("develop", "vibey-gh: develop")
    assert [rule["type"] for rule in document["rules"]] == [
        "deletion",
        "non_fast_forward",
        "pull_request",
    ]
    assert document["rules"][2]["parameters"]["required_approving_review_count"] == 2


def test_forgejo_rules_route_post_and_patch():
    forge, transport = forgejo(
        {f"{PROTECTIONS} POST": ({}, ""), f"{PROTECTIONS}/develop PATCH": ({}, "")}
    )
    document = Diff.build_ruleset("develop", expressible())
    payload, _ = ForgejoBranchRules().protection(document)
    assert payload is not None
    assert forge.create_branch_rules(document) == (True, "")
    assert forge.update_branch_rules("develop", document) == (True, "")
    posted, patched = transport.calls
    assert posted[:2] == (PROTECTIONS, "POST")
    assert json.loads(posted[2]) == {**payload, "rule_name": "develop"}
    assert patched[:2] == (f"{PROTECTIONS}/develop", "PATCH")
    assert json.loads(patched[2]) == payload
    forge, _ = forgejo()
    assert forge.create_branch_rules(document) == (False, f"no route for {PROTECTIONS} POST")


def test_github_rules_are_listed_then_fetched_by_id(tmp_path, fake_gh):
    listing = [{"name": "other", "id": 1}, "odd", {"name": "vibey-gh: develop", "id": 5}]
    found = {"id": 5, "name": "vibey-gh: develop", "rules": []}
    fake_gh.script(
        {
            "api repos/o/r/rulesets": {"out": json.dumps(listing)},
            "api repos/o/r/rulesets/5": {"out": json.dumps(found)},
        }
    )
    forge = GitHubForge(root=tmp_path, repository="o/r")
    assert forge.branch_rules("vibey-gh: develop", "develop") == (found, "")
    assert forge.branch_rules("vibey-gh: main", "main") == (None, "")
    cwd = str(tmp_path.resolve())
    first = {"argv": ["api", "repos/o/r/rulesets"], "cwd": cwd, "stdin": None}
    assert fake_gh.invocations()[0] == first


def test_github_rules_say_why_they_could_not_be_read(tmp_path, fake_gh):
    forge = GitHubForge(root=tmp_path, repository="o/r")
    name = "vibey-gh: develop"
    fake_gh.script({"api repos/o/r/rulesets": {"code": 1, "err": "HTTP 403"}})
    rules, problem = forge.branch_rules(name, "develop")
    assert rules is None and "HTTP 403" in problem
    fake_gh.script({"api repos/o/r/rulesets": {"out": "{}"}})
    odd = "`gh api repos/o/r/rulesets` did not answer a list"
    assert forge.branch_rules(name, "develop") == (None, odd)
    listing = {"out": json.dumps([{"name": name, "id": 5}])}
    fake_gh.script(
        {
            "api repos/o/r/rulesets": listing,
            "api repos/o/r/rulesets/5": {"code": 1, "err": "HTTP 500"},
        }
    )
    rules, problem = forge.branch_rules(name, "develop")
    assert rules is None and "HTTP 500" in problem
    fake_gh.script({"api repos/o/r/rulesets": listing, "api repos/o/r/rulesets/5": {"out": "[]"}})
    assert forge.branch_rules(name, "develop") == (None, "")
    fake_gh.script({"api repos/o/r/rulesets": {"out": ""}})
    assert forge.branch_rules(name, "develop") == (None, "")


def test_github_rules_are_posted_and_put_as_json_on_stdin(tmp_path, fake_gh):
    post = "api repos/o/r/rulesets --method POST --input -"
    put = "api repos/o/r/rulesets/5 --method PUT --input -"
    document = Diff.build_ruleset("develop", expressible())
    forge = GitHubForge(root=tmp_path, repository="o/r")
    fake_gh.script({post: {"read_stdin": True}, put: {"read_stdin": True}})
    assert forge.create_branch_rules(document) == (True, "")
    assert forge.update_branch_rules("5", document) == (True, "")
    assert [call["stdin"] for call in fake_gh.invocations()] == [json.dumps(document)] * 2
    failed = {"code": 1, "err": "HTTP 422\n", "read_stdin": True}
    fake_gh.script({post: failed, put: failed})
    posted = "gh api repos/o/r/rulesets --method POST: HTTP 422"
    assert forge.create_branch_rules(document) == (False, posted)
    replaced = "gh api repos/o/r/rulesets/5 --method PUT: HTTP 422"
    assert forge.update_branch_rules("5", document) == (False, replaced)


def test_github_rules_report_an_unnameable_repository_and_a_missing_gh(tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    unbound = GitHubForge(root=tmp_path)
    missing = "the GitHub CLI (`gh`) is not installed"
    assert unbound.branch_rules("n", "develop") == (None, missing)
    assert unbound.create_branch_rules({}) == (False, missing)
    assert unbound.update_branch_rules("5", {}) == (False, missing)
    bound = GitHubForge(root=tmp_path, repository="o/r")
    assert bound.create_branch_rules({}) == (False, missing)


def test_gitlab_and_bitbucket_branch_rules_are_not_supported():
    for forge_type, kind, why in (
        (
            GitLabForge,
            "gitlab",
            "GitLab expresses protection as protected branches plus paid-tier approval and push "
            "rules, which vibey-gh does not map rulesets onto",
        ),
        (
            BitbucketForge,
            "bitbucket",
            "Bitbucket expresses protection as branch restrictions, "
            "which vibey-gh does not map rulesets onto",
        ),
    ):
        transport = RoutedTransport()
        forge = forge_type(root=".", repository="o/r", transport=transport)
        problem = f"{kind} does not support branch rules: {why}"
        assert forge.branch_rules("n", "develop") == (None, problem)
        assert forge.create_branch_rules({}) == (False, problem)
        assert forge.update_branch_rules("1", {}) == (False, problem)
        assert transport.calls == []


# --- the declared profile (#538) ---

LINEAR = "no merge commits on Forgejo yet"
QUEUE = "the merge train serialises merges"
THREADS = "review threads are not a Forgejo rule"
BYPASS = "Forgejo whitelists are a follow-up"

DECLARED = ForgejoRulesProfile(
    map=("require_last_push_approval", "require_code_owner_review"),
    waive=(
        ("required_review_thread_resolution", THREADS),
        ("required_linear_history", LINEAR),
        ("bypass_actors", BYPASS),
        ("merge_queue", QUEUE),
    ),
)


def _every_refused_rule() -> dict[str, Any]:
    document = Diff.build_ruleset("develop", RulesetsConfig().integration)
    [pull] = [rule for rule in document["rules"] if rule["type"] == "pull_request"]
    pull["parameters"]["require_code_owner_review"] = True
    pull["parameters"]["require_last_push_approval"] = True
    pull["parameters"].pop("allowed_merge_methods", None)
    return document


def test_default_profile_keeps_forge_0g_refusals() -> None:
    document = _every_refused_rule()

    payload, problem = ForgejoBranchRules().protection(document)

    assert payload is None
    for name in (
        "bypass_actors",
        "required_linear_history",
        "required_review_thread_resolution",
        "require_code_owner_review",
        "require_last_push_approval",
    ):
        assert name in problem
    assert ForgejoBranchRules().waivers(document) == ()


def test_mapped_rules_translate_and_waived_rules_are_dropped() -> None:
    payload, problem = ForgejoBranchRules(DECLARED).protection(_every_refused_rule())

    assert problem == "" and payload is not None
    assert payload["dismiss_stale_approvals"] is True
    assert payload["block_on_official_review_requests"] is True


def test_a_mapped_rule_that_is_absent_changes_nothing() -> None:
    document = Diff.build_ruleset("develop", expressible())

    assert ForgejoBranchRules(DECLARED).protection(document) == (
        ForgejoBranchRules().protection(document)
    )


def test_waived_rules_are_listed_in_the_fixed_order_when_present() -> None:
    rules = ForgejoBranchRules(DECLARED)

    assert rules.waivers(_every_refused_rule()) == (
        f"WAIVED on Forgejo: required_linear_history — {LINEAR}",
        f"WAIVED on Forgejo: required_review_thread_resolution — {THREADS}",
        f"WAIVED on Forgejo: bypass_actors — {BYPASS}",
    )
    assert rules.waivers({"rules": [{"type": "merge_queue"}]}) == (
        f"WAIVED on Forgejo: merge_queue — {QUEUE}",
    )
    assert rules.waivers(Diff.build_ruleset("develop", expressible())) == ()


def test_partially_declared_profile_still_refuses_the_rest() -> None:
    profile = ForgejoRulesProfile(waive=(("merge_queue", QUEUE),))
    document = Diff.build_ruleset("develop", RulesetsConfig().integration)
    document["rules"].append({"type": "merge_queue"})

    payload, problem = ForgejoBranchRules(profile).protection(document)

    items = "bypass_actors, required_linear_history, required_review_thread_resolution"
    assert (payload, problem) == (None, REFUSED + items)


def test_a_waiver_never_covers_what_the_profile_cannot_name() -> None:
    document = {**_every_refused_rule(), "enforcement": "disabled"}

    _, problem = ForgejoBranchRules(DECLARED).protection(document)

    assert problem == REFUSED + "enforcement 'disabled'"


def test_the_waived_and_mapped_rules_read_back_as_drift() -> None:
    """Known difference: Forgejo stores neither a waived rule nor the name of a mapped one, so
    a reconcile of a profiled document finds drift and writes the same protection again."""
    rules = ForgejoBranchRules(DECLARED)
    document = _every_refused_rule()
    payload, _ = rules.protection(document)
    assert payload is not None

    read_back = rules.document(payload, document["name"], "develop")

    assert Diff.diff_ruleset(document, read_back).changed is True


class _LoggedTransport(RoutedTransport):
    """Notes what stderr already held when each request was sent."""

    def __init__(self, capsys: pytest.CaptureFixture[str]) -> None:
        super().__init__(
            {f"{PROTECTIONS} POST": ({}, ""), f"{PROTECTIONS}/develop PATCH": ({}, "")}
        )
        self.capsys = capsys
        self.seen: list[str] = []

    def survey(self, args: Any, *, cwd: Any = None, stdin: str | None = None) -> tuple[Any, str]:
        self.seen.append(self.capsys.readouterr().err)
        return super().survey(args, cwd=cwd, stdin=stdin)


@pytest.mark.parametrize("verb", ["create", "update"])
def test_waivers_are_printed_before_the_write(
    verb: str, capsys: pytest.CaptureFixture[str]
) -> None:
    transport = _LoggedTransport(capsys)
    forge = ForgejoForge(
        root=".", repository="o/r", transport=transport, rules=ForgejoBranchRules(DECLARED)
    )
    document = _every_refused_rule()

    if verb == "create":
        assert forge.create_branch_rules(document) == (True, "")
    else:
        assert forge.update_branch_rules("develop", document) == (True, "")

    [before] = transport.seen
    assert before.splitlines() == list(ForgejoBranchRules(DECLARED).waivers(document))


def test_the_selector_hands_forgejo_the_declared_profile(tmp_path: Path) -> None:
    config = GhConfig(
        root=tmp_path,
        platform=PlatformConfig(kind="forgejo", repository="o/r"),
        rulesets=RulesetsConfig(forgejo=DECLARED),
    )

    forge = ForgeSelector().select(config)

    assert isinstance(forge, ForgejoForge)
    assert forge.rules.waivers(_every_refused_rule())
