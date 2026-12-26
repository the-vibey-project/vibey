# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Policy, persistence, and privileged-workflow tests for PR automation."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import vibey.infrastructure.gh.services.pr_automation as pa
from tests.fakes.gh_git import ScriptedGitRunner
from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.models.automation_state import AutomationState
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.models.pr_automation_observability_config import (
    PrAutomationObservabilityConfig,
)
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.pr_automation import PrAutomation


def cfg(tmp_path: Path, **automation) -> GhConfig:
    return GhConfig(
        root=tmp_path,
        owner="owner",
        trusted_authors=("trusted[bot]",),
        pr_automation=PrAutomationConfig(**automation),
    )


def pr(**changes):
    value = {
        "number": 12,
        "title": "change",
        "state": "OPEN",
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "reviewDecision": "",
        "headRefOid": "abc",
        "headRefName": "topic",
        "baseRefName": "develop",
        "author": {"login": "owner"},
        "labels": [],
        "comments": [],
        "statusCheckRollup": [],
    }
    value.update(changes)
    return value


def check(name="CI", status="COMPLETED", conclusion="SUCCESS", **extra):
    return {"name": name, "status": status, "conclusion": conclusion, **extra}


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"scan_workflows": ()}, "must not be empty"),
        ({"max_repair_attempts": 0}, "between 1 and 10"),
        ({"max_repair_attempts": 11}, "between 1 and 10"),
        ({"model": "  "}, "model must not be empty"),
        ({"scan_workflows": ("CI", "")}, "entries must be non-empty"),
        ({"ignored_checks": ("x", "x")}, "entries must be unique"),
    ],
)
def test_config_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        PrAutomationConfig(**kwargs)


def test_config_parses_public_surface(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text("""[pr_automation]
enabled = false
scan_workflows = []
ignored_checks = ["custom"]
max_repair_attempts = 7
model = "model-x"
review_untrusted_authors = false
repair_untrusted_authors = false
replace_fork_prs = false
retain_schedule_backstop = false

[pr_automation.observability]
sanitized_progress = false
archive_execution_file = false
allow_private_full_output = true
""")
    value = InfrastructureGhConfig.load_config(tmp_path).pr_automation
    assert value == PrAutomationConfig(
        enabled=False,
        scan_workflows=(),
        ignored_checks=("custom",),
        max_repair_attempts=7,
        model="model-x",
        review_untrusted_authors=False,
        repair_untrusted_authors=False,
        replace_fork_prs=False,
        retain_schedule_backstop=False,
        observability=PrAutomationObservabilityConfig(
            sanitized_progress=False,
            archive_execution_file=False,
            allow_private_full_output=True,
        ),
    )


def test_rendered_workflow_uses_config_and_is_valid_yaml_shape(tmp_path):
    split = Path(pa.__file__).parent.parent / "templates/workflows"
    evaluate_source = split / "pr-evaluate.yml"
    review_source = split / "pr-review.yml"
    rendered = Action.render_workflow(
        evaluate_source,
        cfg(
            tmp_path,
            scan_workflows=("CI: strict", "Docs"),
            model="chosen-model",
            retain_schedule_backstop=False,
            observability=PrAutomationObservabilityConfig(
                sanitized_progress=False,
                archive_execution_file=False,
                allow_private_full_output=True,
            ),
        ),
    )
    assert 'workflows: ["CI: strict", "Docs"]' in rendered
    assert "schedule backstop disabled" in rendered
    assert "track_progress: ${{ false &&" not in rendered
    assert "__VIBEY_GH_" not in rendered

    review = Action.render_workflow(
        review_source,
        cfg(
            tmp_path,
            scan_workflows=("CI: strict", "Docs"),
            model="chosen-model",
            retain_schedule_backstop=False,
            observability=PrAutomationObservabilityConfig(
                sanitized_progress=False,
                archive_execution_file=False,
                allow_private_full_output=True,
            ),
        ),
    )
    assert "--model chosen-model" in review
    assert "track_progress: ${{ false &&" in review
    assert "github.event_name == 'pull_request'" in review
    assert (
        "github.event_name == 'workflow_dispatch'"
        not in review.split("track_progress:", 1)[1].splitlines()[0]
    )
    assert "&& true }}" in review
    assert "execution_file != '' && false" in review
    assert "__VIBEY_GH_" not in review

    intake = evaluate_source.with_name("branch-intake.yml")
    rendered_intake = Action.render_workflow(intake, cfg(tmp_path))
    assert "- develop" in rendered_intake
    assert "- main" in rendered_intake
    assert "__VIBEY_GH_" not in rendered_intake


def test_installation_notices_report_missing_secrets():
    only_one = RecordingForge(secret_names=(frozenset({"ANTHROPIC_API_KEY"}), ""))
    notices = Action.installation_notices(forge=only_one)
    assert any("AUTOMERGE_TOKEN" in item for item in notices)
    assert not any("ANTHROPIC_API_KEY" in item for item in notices)
    assert ("secret_names",) in only_one.calls
    none_set = RecordingForge(secret_names=(frozenset(), ""))
    assert any("ANTHROPIC_API_KEY" in item for item in Action.installation_notices(forge=none_set))


def test_installation_notices_degrade_when_gh_is_not_installed():
    """`install` writes every file BEFORE it asks for notices, so a missing `gh` raising
    FileNotFoundError here turned a finished install into a traceback and exit 1."""
    missing = "the GitHub CLI (`gh`) is not installed"
    notices = Action.installation_notices(forge=RecordingForge(secret_names=(frozenset(), missing)))
    expected = f"could not list repository secrets ({missing}); skipping secret/permission checks"
    assert expected in notices
    assert not any("configure repository secret" in item for item in notices)


def test_installation_notices_list_secrets_with_todays_argv(tmp_path, fake_gh):
    fake_gh.script({"secret list --json name": {"out": '[{"name":"ANTHROPIC_API_KEY"}]'}})
    notices = Action.installation_notices(forge=GitHubForge(root=tmp_path))
    assert "configure repository secret AUTOMERGE_TOKEN" in notices
    assert "configure repository secret ANTHROPIC_API_KEY" not in notices
    cwd = str(tmp_path.resolve())
    expected = [{"argv": ["secret", "list", "--json", "name"], "cwd": cwd, "stdin": None}]
    assert fake_gh.invocations() == expected


def test_install_finishes_when_gh_is_not_on_path(tmp_path, monkeypatch, capsys):
    """The reproduction: `vibey-gh install` on a PATH that reaches git but not `gh`.

    A PATH holding only a link to the real git, rather than a literal `/usr/bin:/bin`:
    GitHub's Ubuntu runners install `gh` into /usr/bin, where that literal would find it.
    """
    import shutil

    from vibey.cli.gh.services.cli import Cli

    git = shutil.which("git")
    assert git, "the suite already needs git on PATH"
    repo, bin_dir = tmp_path / "repo", tmp_path / "bin"
    repo.mkdir()
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(git)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".vibey-gh.toml").write_text('[platform]\nkind = "github"\n[install]\nworkflows = []\n')
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", str(bin_dir))
    assert shutil.which("gh") is None
    assert Cli.main(["install"]) == 0
    out = capsys.readouterr().out
    notice = (
        "notice: could not list repository secrets (the GitHub CLI (`gh`) is not installed); "
        "skipping secret/permission checks"
    )
    assert notice in out
    assert (repo / ".githooks").is_dir()


@pytest.mark.parametrize(
    "changes,state,reason",
    [
        ({"headRefOid": "new"}, "blocked", "stale event"),
        ({"state": "CLOSED"}, "blocked", "not open"),
        ({"isDraft": True}, "pending", "draft awaiting a stable head"),
        ({"mergeable": "CONFLICTING"}, "conflict", "conflicts"),
        ({"reviewDecision": "CHANGES_REQUESTED"}, "blocked", "requested changes"),
        ({"labels": [PrAutomation.BLOCKED_LABEL]}, "blocked", "operator"),
        ({"labels": [{"name": PrAutomation.EXHAUSTED_LABEL}]}, "blocked", "exhausted"),
        (
            {"statusCheckRollup": [check(status="IN_PROGRESS", conclusion=None)]},
            "pending",
            "running",
        ),
        ({"statusCheckRollup": [check(conclusion="CANCELLED")]}, "blocked", "rerun"),
        ({"statusCheckRollup": [check(conclusion="FAILURE")]}, "repair", "failing"),
    ],
)
def test_evaluation_states(tmp_path, changes, state, reason):
    result = PrAutomation.evaluate(pr(**changes), cfg(tmp_path), expected_sha="abc")
    assert result.state == state
    assert reason in result.reason
    assert json.loads(result.to_json())["state"] == state


def test_evaluation_ignores_own_checks_and_accepts_context_shape(tmp_path):
    result = PrAutomation.evaluate(
        pr(
            statusCheckRollup=[
                check("PR automation / gate", conclusion="FAILURE"),
                check("gate", conclusion="FAILURE"),
                {"context": "legacy", "conclusion": "NEUTRAL", "targetUrl": "u"},
                {"name": "skip", "conclusion": "SKIPPED", "detailsUrl": "v"},
            ]
        ),
        cfg(tmp_path),
        expected_sha="abc",
    )
    # Reaching the review stage is what proves the rollup was read correctly: the two own
    # checks were ignored and the legacy `context` entry counted as a real passing scan.
    assert result.state == "review"


def test_a_conflicted_draft_is_resolved_rather_than_stranded(tmp_path):
    """The deadlock: `ready_draft` will not promote a conflicted draft *because* it
    conflicts, and conflict resolution never ran *because* it was a draft. Every
    branch-intake and issue-solution pull request starts as a draft, so this stranded all
    of them.
    """
    config = cfg(tmp_path)
    conflicted = pr(isDraft=True, mergeable="CONFLICTING")
    decision = PrAutomation.evaluate(conflicted, config, expected_sha="abc")
    assert decision.state == "conflict"
    assert decision.repair_attempt == 1

    # A fork draft still stays untouched: its conflict path closes the contributor's PR.
    fork = pr(isDraft=True, mergeable="CONFLICTING", isCrossRepository=True)
    assert PrAutomation.evaluate(fork, config, expected_sha="abc").state == "pending"
    # Once that fork PR is ready for review, the ordinary replacement path applies again.
    ready_fork = pr(mergeable="CONFLICTING", isCrossRepository=True)
    assert PrAutomation.evaluate(ready_fork, config, expected_sha="abc").state == "conflict"

    # An ordinary draft with no conflict is still nonterminal.
    assert PrAutomation.evaluate(pr(isDraft=True), config, expected_sha="abc").state == "pending"

    # Operator control still outranks conflict resolution for a draft.
    blocked = pr(
        isDraft=True, mergeable="CONFLICTING", labels=[{"name": PrAutomation.BLOCKED_LABEL}]
    )
    assert PrAutomation.evaluate(blocked, config, expected_sha="abc").state == "blocked"
    spent = AutomationState("abc", "abc", attempts=3)
    exhausted = PrAutomation.evaluate(conflicted, config, expected_sha="abc", stored=spent)
    assert exhausted.state == "blocked"
    assert "conflict resolution budget is exhausted" in exhausted.reason


def test_an_outside_author_can_never_steer_automation_at_a_permanent_branch(tmp_path):
    """GitHub already refuses them write access; this is the defence behind that.

    Both shapes are terminal, so no review, repair, conflict resolution, or gate runs —
    automation simply never acts on a pull request from an outside author that points at
    a permanent branch from either end.
    """
    config = cfg(tmp_path)
    outsider = {"login": "stranger"}

    for head in ("develop", "main", config.integration_branch, config.release_branch):
        decision = PrAutomation.evaluate(
            pr(author=outsider, headRefName=head, statusCheckRollup=[check()]),
            config,
            expected_sha="abc",
        )
        assert decision.state == "blocked"
        assert "may not propose from" in decision.reason

    for base in ("main", config.release_branch):
        decision = PrAutomation.evaluate(
            pr(author=outsider, baseRefName=base, statusCheckRollup=[check()]),
            config,
            expected_sha="abc",
        )
        assert decision.state == "blocked"
        assert "may not target" in decision.reason

    # A trusted author still promotes normally: the promotion PR's head IS the
    # integration branch, and blocking that would stop every release.
    promotion = pr(headRefName="develop", baseRefName="main", statusCheckRollup=[check()])
    assert PrAutomation.evaluate(promotion, config, expected_sha="abc").state != "blocked"
    # And an outside author's ordinary contribution is unaffected.
    ordinary = pr(author=outsider, headRefName="feature/x", statusCheckRollup=[check()])
    assert PrAutomation.evaluate(ordinary, config, expected_sha="abc").state != "blocked"


def test_the_review_loop_is_bounded_for_a_trusted_author_too(tmp_path):
    """The workflow reviews every author, so every author's review loop needs a budget.

    A trusted author previously fell straight through to `ready`, leaving the
    review-to-repair cycle in the workflow with nothing bounding it at all.
    """
    config = cfg(tmp_path, max_repair_attempts=2)
    green = pr(statusCheckRollup=[check()])
    assert PrAutomation._trusted(green, config), "fixture must be a trusted author for this test"

    below = AutomationState("abc", "abc", attempts=1)
    assert PrAutomation.evaluate(green, config, expected_sha="abc", stored=below).state == "review"

    verdict = AutomationState("abc", "abc", attempts=1, review_sha="abc", review_passed=False)
    findings = PrAutomation.evaluate(green, config, expected_sha="abc", stored=verdict)
    assert findings.state == "repair" and findings.repair_attempt == 2

    # A head that has never been reviewed always gets one, even with the budget spent: a
    # repair that already fixed every finding must not be escalated on a superseded verdict
    # from the head it replaced (issue #161). Dispatching the review costs no attempt.
    spent_but_unreviewed = AutomationState("abc", "abc", attempts=2)
    fresh_review = PrAutomation.evaluate(
        green, config, expected_sha="abc", stored=spent_but_unreviewed
    )
    assert fresh_review.state == "review"

    # Only a CURRENT review's own actionable findings, with the budget spent, is exhaustion.
    spent = AutomationState("abc", "abc", attempts=2, review_sha="abc", review_passed=False)
    blocked = PrAutomation.evaluate(green, config, expected_sha="abc", stored=spent)
    assert blocked.state == "blocked"
    assert "review repair budget is exhausted" in blocked.reason

    passed = AutomationState("abc", "abc", attempts=1, review_sha="abc", review_passed=True)
    assert PrAutomation.evaluate(green, config, expected_sha="abc", stored=passed).state == "ready"

    # Even with the budget fully spent, a current, passing review still reaches ready.
    spent_and_passed = AutomationState(
        "abc", "abc", attempts=2, review_sha="abc", review_passed=True
    )
    assert (
        PrAutomation.evaluate(green, config, expected_sha="abc", stored=spent_and_passed).state
        == "ready"
    )


def test_an_outside_author_with_review_disabled_still_reaches_ready(tmp_path):
    config = cfg(tmp_path, review_untrusted_authors=False)
    green = pr(author={"login": "stranger"}, statusCheckRollup=[check()])
    assert PrAutomation.evaluate(green, config, expected_sha="abc", stored=None).state == "ready"


def test_a_spent_repair_budget_can_be_refilled_a_bounded_number_of_times(tmp_path):
    """A budget that never refills turns a transient outage into a permanent stop; one
    that refills forever is no budget. So the refill is itself budgeted."""
    from vibey.infrastructure.gh.models.branch_sync_config import BranchSyncConfig

    config = GhConfig(root=tmp_path, owner="owner", branch_sync=BranchSyncConfig(max_self_heals=2))
    state = AutomationState("abc", "abc", attempts=3)
    exhausted = [{"name": PrAutomation.EXHAUSTED_LABEL}]
    current = pr(labels=exhausted, comments=[{"body": PrAutomation.state_body(state, "x")}])
    saved: list = []
    forge = RecordingForge(
        change_request_with_thread=(current, ""),
        update_comment=lambda comment, body: (saved.append(body) or True, ""),
        remove_label=(True, ""),
    )

    first = PrAutomation.self_heal(12, config, forge=forge)
    assert first["healed"] and first["heal"] == 1
    healed = PrAutomation.parse_state([saved[0]])
    assert healed is not None
    assert healed.attempts == 0 and healed.heals == 1
    assert healed.review_sha is None and healed.review_passed is None
    assert [h["kind"] for h in healed.history][-1] == "self-heal"
    assert ("remove_label", 12, PrAutomation.EXHAUSTED_LABEL) in forge.calls

    # The refill count rides in the same durable state, so it survives to bound the next.
    spent = AutomationState("abc", "abc", attempts=3, heals=2)
    spent_pr = pr(labels=exhausted, comments=[{"body": PrAutomation.state_body(spent, "x")}])
    spent_forge = RecordingForge(change_request_with_thread=(spent_pr, ""))
    refused = PrAutomation.self_heal(12, config, forge=spent_forge)
    assert not refused["healed"] and "budget of 2 is spent" in refused["reason"]

    idle = RecordingForge(change_request_with_thread=(pr(), ""))
    expected = {"pr": 12, "healed": False, "reason": "not exhausted"}
    assert PrAutomation.self_heal(12, config, forge=idle) == expected


def test_self_heal_starts_a_lineage_when_no_state_exists(tmp_path):
    written: list = []
    forge = RecordingForge(
        change_request_with_thread=(pr(labels=[{"name": PrAutomation.EXHAUSTED_LABEL}]), ""),
        comment_on_change_request=lambda number, body: (written.append(body) or True, ""),
        remove_label=(True, ""),
    )
    assert PrAutomation.self_heal(12, GhConfig(root=tmp_path), forge=forge)["healed"]
    started = PrAutomation.parse_state([written[0]])
    assert started is not None and started.lineage_sha == "abc"


def test_exhausted_pull_requests_are_listed_by_label(monkeypatch, tmp_path, fake_gh):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    listing = (
        f"pr list --repo o/r --state open --label {PrAutomation.EXHAUSTED_LABEL} --json number"
    )
    fake_gh.script({listing: {"out": '[{"number": 4}, {"number": 9}]'}})
    assert PrAutomation.exhausted_pull_requests(GhConfig(root=tmp_path), forge=forge) == [4, 9]
    expected = [{"argv": listing.split(), "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    fake_gh.script({listing: {"out": "null"}})
    assert PrAutomation.exhausted_pull_requests(GhConfig(root=tmp_path), forge=forge) == []


def test_a_human_push_persists_a_fresh_attempt_budget():
    """`evaluate` always computed the lineage reset; only the record never applied it."""
    spent = AutomationState(lineage_sha="old", current_sha="old", attempts=3)
    pushed = pr(headRefOid="new", comments=[PrAutomation.state_body(spent, "x")])
    fresh = PrAutomation.updated_state(pushed, {"head_sha": "new", "pass": True}, kind="review")
    assert fresh.attempts == 0
    assert fresh.lineage_sha == "new" and fresh.current_sha == "new"
    assert [item["kind"] for item in fresh.history] == ["review"]

    # A bot repair advances the head as it records, so it must NOT look like a new
    # lineage — otherwise the budget would reset on every repair and bound nothing.
    carried = AutomationState(lineage_sha="new", current_sha="new", attempts=1)
    repaired = pr(headRefOid="newer", comments=[PrAutomation.state_body(carried, "x")])
    after = PrAutomation.updated_state(
        repaired, {"head_sha": "newer", "fixable": True}, kind="repair"
    )
    assert after.attempts == 2 and after.lineage_sha == "new" and after.current_sha == "newer"

    # And a review recorded for the head that repair just produced continues the lineage.
    again = pr(headRefOid="newer", comments=[PrAutomation.state_body(after, "x")])
    continued = PrAutomation.updated_state(
        again, {"head_sha": "newer", "pass": False}, kind="review"
    )
    assert continued.attempts == 2 and continued.lineage_sha == "new"


def test_evaluation_waits_when_no_scan_result_exists(tmp_path):
    result = PrAutomation.evaluate(pr(), cfg(tmp_path), expected_sha="abc")
    assert result.state == "pending" and "no current-head" in result.reason


def test_retry_and_untrusted_review_policy(tmp_path):
    failed = pr(author={"login": "outsider"}, statusCheckRollup=[check(conclusion="FAILURE")])
    state = AutomationState("abc", "abc", attempts=3)
    assert (
        PrAutomation.evaluate(failed, cfg(tmp_path), expected_sha="abc", stored=state).state
        == "blocked"
    )
    assert (
        PrAutomation.evaluate(
            failed, cfg(tmp_path, repair_untrusted_authors=False), expected_sha="abc"
        ).state
        == "blocked"
    )

    green = pr(author={"login": "outsider"}, statusCheckRollup=[check()])
    assert PrAutomation.evaluate(green, cfg(tmp_path), expected_sha="abc").state == "review"
    findings = AutomationState("abc", "abc", review_sha="abc", review_passed=False)
    assert (
        PrAutomation.evaluate(green, cfg(tmp_path), expected_sha="abc", stored=findings).state
        == "repair"
    )
    findings.attempts = 3
    assert (
        PrAutomation.evaluate(green, cfg(tmp_path), expected_sha="abc", stored=findings).state
        == "blocked"
    )
    passed = AutomationState("abc", "abc", review_sha="abc", review_passed=True)
    assert (
        PrAutomation.evaluate(green, cfg(tmp_path), expected_sha="abc", stored=passed).state
        == "ready"
    )
    assert (
        PrAutomation.evaluate(
            green, cfg(tmp_path, review_untrusted_authors=False), expected_sha="abc"
        ).state
        == "ready"
    )


def test_conflict_resolution_uses_and_enforces_repair_budget(tmp_path):
    conflicting = pr(mergeable="CONFLICTING", statusCheckRollup=[check()])
    first = PrAutomation.evaluate(conflicting, cfg(tmp_path), expected_sha="abc")
    assert first.state == "conflict"
    assert first.repair_attempt == 1
    assert first.failed_checks == ("Merge conflict with develop",)
    exhausted = AutomationState("abc", "abc", attempts=3)
    result = PrAutomation.evaluate(conflicting, cfg(tmp_path), expected_sha="abc", stored=exhausted)
    assert result.state == "blocked"
    assert "conflict resolution budget" in result.reason


def test_operator_block_takes_precedence_over_conflict(tmp_path):
    blocked_and_conflicting = pr(
        mergeable="CONFLICTING",
        labels=[PrAutomation.BLOCKED_LABEL],
        statusCheckRollup=[check()],
    )
    result = PrAutomation.evaluate(blocked_and_conflicting, cfg(tmp_path), expected_sha="abc")
    assert result.state == "blocked"
    assert "operator" in result.reason


def test_external_repair_is_untrusted_even_for_owner(tmp_path):
    result = PrAutomation.evaluate(
        pr(labels=[PrAutomation.EXTERNAL_REPAIR_LABEL], statusCheckRollup=[check()]),
        cfg(tmp_path),
        expected_sha="abc",
    )
    assert result.trusted is False and result.state == "review"


@pytest.mark.parametrize("branch", ("", ":main", "topic:other", "--delete"))
def test_repair_refspec_rejects_deletion_or_option_syntax(branch):
    with pytest.raises(ValueError, match="unsafe repair branch"):
        PrAutomation.repair_refspec(branch)


@pytest.mark.parametrize("branch", ("topic", "develop", "main"))
def test_repair_refspec_allows_forward_updates_including_protected_branches(branch):
    assert PrAutomation.repair_refspec(branch) == f"HEAD:refs/heads/{branch}"


def test_state_marker_round_trip_and_malformed_comments():
    assert PrAutomation.parse_state(["ordinary", "<!-- vibey-gh-pr-automation:{bad} -->"]) is None
    # A well-formed payload from an older or foreign schema is not usable state.
    assert PrAutomation.parse_state(['<!-- vibey-gh-pr-automation:{"attempts":1} -->']) is None
    state = AutomationState("a", "b", 2, history=[{"kind": "repair"}])
    body = PrAutomation.state_body(state, " summary ")
    assert PrAutomation.parse_state([{"body": body}]) == state
    assert "summary" in body


def test_state_updates_review_repair_and_rejects_unknown_kind():
    review = PrAutomation.updated_state(pr(), {"head_sha": "abc", "pass": True}, kind="review")
    assert review.review_sha == "abc" and review.review_passed is True
    repair = PrAutomation.updated_state(
        pr(comments=[PrAutomation.state_body(review, "x")]),
        {"head_sha": "def", "fixable": True},
        kind="repair",
    )
    assert repair.attempts == 1 and repair.current_sha == "def" and repair.review_sha is None
    no_charge = PrAutomation.updated_state(pr(), {"fixable": False}, kind="repair")
    assert no_charge.attempts == 0
    with pytest.raises(ValueError, match="unknown record kind"):
        PrAutomation.updated_state(pr(), {}, kind="other")


def completed(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


def test_github_helpers_and_state_persistence(monkeypatch, tmp_path, fake_gh):
    monkeypatch.delenv("GH_REPO", raising=False)
    forge = GitHubForge(root=tmp_path)
    state = AutomationState("a", "a")
    body = PrAutomation.state_body(state, "s")
    stored = PrAutomation.state_body(state, "x")
    mutation = (
        "mutation($id:ID!,$body:String!){updateIssueComment(input:{id:$id,body:$body})"
        "{issueComment{id}}}"
    )
    named = {"out": '{"nameWithOwner":"o/r"}'}
    fake_gh.script(
        {
            "repo view --json nameWithOwner": named,
            f"pr comment 1 --repo o/r --body {body}": {},
            f"api repos/o/r/issues/comments/9 --method PATCH --field body={body}": {},
            f"api graphql --field query={mutation} --field id=IC_node --field body={body}": {},
            f"pr comment 2 --repo explicit/repository --body {body}": {},
        }
    )
    PrAutomation.upsert_state(1, state, "s", [], forge=forge)
    PrAutomation.upsert_state(1, state, "s", [{"body": "hello"}], forge=forge)
    PrAutomation.upsert_state(1, state, "s", [{"body": stored, "databaseId": 9}], forge=forge)
    node = {"body": stored, "databaseId": None, "id": "IC_node"}
    PrAutomation.upsert_state(1, state, "s", [node], forge=forge)
    argvs = [call["argv"] for call in fake_gh.invocations()]
    assert any(argv[:2] == ["pr", "comment"] for argv in argvs)
    assert any("issues/comments/9" in " ".join(argv) for argv in argvs)
    assert any(argv[:2] == ["api", "graphql"] for argv in argvs)
    with pytest.raises(RuntimeError, match="comment has no ID"):
        PrAutomation.upsert_state(1, state, "s", [{"body": stored}], forge=forge)

    monkeypatch.setenv("GH_REPO", "explicit/repository")
    fake_gh.forget()
    PrAutomation.upsert_state(2, state, "s", [], forge=forge)
    (explicit,) = fake_gh.invocations()
    assert "explicit/repository" in explicit["argv"]
    assert explicit["cwd"] == str(tmp_path.resolve())

    with pytest.raises(RuntimeError, match="persist"):
        PrAutomation.upsert_state(1, state, "s", [], forge=forge)


def test_trust_without_an_owner(tmp_path):
    config = GhConfig(root=tmp_path, owner="", trusted_authors=("trusted",))
    assert PrAutomation._trusted(pr(author={"login": "trusted"}), config)


def test_fetch_evaluate_record_and_labels(tmp_path):
    written: list = []
    forge = RecordingForge(
        change_request_with_thread=(pr(), ""),
        comment_on_change_request=lambda number, body: (written.append(body) or True, ""),
        create_label=(True, ""),
    )
    assert PrAutomation.fetch_pr(12, forge=forge)["number"] == 12
    assert PrAutomation.evaluate_pr(12, "abc", cfg(tmp_path), forge=forge).state == "pending"
    payload = {"head_sha": "abc", "pass": True, "summary": "ok"}
    state = PrAutomation.record(12, payload, "review", forge=forge)
    assert state.review_passed and written
    PrAutomation.ensure_labels(forge=forge)
    labels = [call for call in forge.calls if call[0] == "create_label"]
    assert len(labels) == 4 and all(call[-1] == ("update_existing", True) for call in labels)


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"headRefOid": "new"}, "stale head"),
        ({"state": "CLOSED", "isDraft": True}, "not an open draft"),
        ({"isDraft": False}, "not an open draft"),
        ({"isDraft": True, "isCrossRepository": True}, "fork drafts"),
        ({"isDraft": True}, "no current-head"),
    ],
)
def test_ready_draft_unstable_states_are_noops(tmp_path, changes, reason):
    forge = RecordingForge(change_request_with_thread=(pr(**changes), ""))
    result = PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=forge)
    assert result["promoted"] is False
    assert reason in result["reason"]
    assert not any(call[0] == "mark_ready" for call in forge.calls)


@pytest.mark.parametrize("author", ("owner", "outsider"))
def test_ready_draft_promotes_green_trusted_or_reviewable_head(tmp_path, author):
    draft = pr(
        isDraft=True,
        isCrossRepository=False,
        author={"login": author},
        statusCheckRollup=[check()],
    )
    forge = RecordingForge(change_request_with_thread=(draft, ""), mark_ready=(True, ""))
    assert PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=forge)["promoted"] is True
    assert ("mark_ready", 12) in forge.calls


def test_ready_draft_reports_github_failure(tmp_path):
    draft = pr(isDraft=True, isCrossRepository=False, statusCheckRollup=[check()])
    forge = RecordingForge(change_request_with_thread=(draft, ""), mark_ready=(False, "denied"))
    with pytest.raises(RuntimeError, match="could not mark PR ready: denied"):
        PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=forge)


def test_mirror_fork_success_and_failures(tmp_path):
    fork = pr(
        author={"login": "alice"},
        headRepositoryOwner={"login": "alice"},
        headRepository={"name": "fork"},
    )
    url = "https://forge.example/alice/fork.git"

    def forge_for(facts, created=(44, "")):
        return RecordingForge(
            change_request_with_thread=(facts, ""),
            fork_clone_url=(url, ""),
            create_change_request=created,
            add_label=(True, ""),
            comment_on_change_request=(True, ""),
            close_change_request=(True, ""),
        )

    git = ScriptedGitRunner()
    forge = forge_for(fork)
    result = PrAutomation.mirror_fork(12, cfg(tmp_path), forge=forge, git=git)
    assert result["replacement_pr"] == 44
    root = cfg(tmp_path).root
    refspec = PrAutomation.repair_refspec("vibey-gh/repair/pr-12-abc").replace("HEAD", "abc", 1)
    assert git.calls == [
        (["git", "fetch", "--quiet", url, "abc"], root),
        (["git", "push", "origin", refspec], root),
    ]
    body = (
        "Repository-owned repair continuation of #12 from @alice.\n\n"
        "Original head: `abc`. The original contributor retains attribution; this branch "
        "exists only because privileged automation cannot write to a contributor fork."
    )
    note = (
        "Repairs continue in #44; closing this fork PR only after preserving its exact head "
        "and attribution."
    )
    opened = (
        "create_change_request",
        ("base", "develop"),
        ("body", body),
        ("head", "vibey-gh/repair/pr-12-abc"),
        ("title", "Repair #12: change"),
    )
    expected = [
        ("fork_clone_url", "alice", "fork"),
        opened,
        ("add_label", 44, PrAutomation.EXTERNAL_REPAIR_LABEL),
        ("comment_on_change_request", 12, note),
        ("close_change_request", 12),
    ]
    skipped = {"repository_name", "change_request_with_thread"}
    assert [call for call in forge.calls if call[0] not in skipped] == expected

    nameless = forge_for(pr(headRepositoryOwner={}, headRepository={}))
    with pytest.raises(RuntimeError, match="does not expose"):
        PrAutomation.mirror_fork(12, cfg(tmp_path), forge=nameless)

    for failure, message, created in (
        ("fetch", "fetch fork", (44, "")),
        ("push", "publish", (44, "")),
        ("create", "could not open replacement pull request: no", (None, "no")),
    ):

        def fail(args, failure=failure):
            return completed(1, err="no") if failure in " ".join(args) else completed()

        with pytest.raises(RuntimeError, match=message):
            PrAutomation.mirror_fork(
                12, cfg(tmp_path), forge=forge_for(fork, created), git=ScriptedGitRunner(fail)
            )


def test_mirror_fork_asks_the_forge_for_the_clone_url_first(tmp_path):
    fork = pr(headRepositoryOwner={"login": "alice"}, headRepository={"name": "fork"})
    forge = RecordingForge(
        change_request_with_thread=(fork, ""),
        fork_clone_url=("", "the change request names no fork repository"),
    )
    with pytest.raises(RuntimeError) as raised:
        PrAutomation.mirror_fork(12, cfg(tmp_path), forge=forge)
    assert str(raised.value) == "the change request names no fork repository"
    assert ("fork_clone_url", "alice", "fork") in forge.calls


def _workflow(tmp_path: Path, filename: str, name: str, body: str) -> None:
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / filename).write_text(f"name: {name}\n\non:\n{body}\n")


def test_scan_workflows_check_is_a_noop_when_disabled_or_absent(tmp_path):
    assert PrAutomation.check_scan_workflows(cfg(tmp_path, enabled=False)).ok
    assert PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Docs",))).ok


def test_scan_workflows_check_ignores_a_name_absent_from_the_repository(tmp_path):
    _workflow(tmp_path, "ci.yml", "CI", "  push:\n")
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Docs",)))
    assert report.ok


@pytest.mark.parametrize("trigger", ["pull_request", "pull_request_target"])
def test_scan_workflows_check_accepts_either_pull_request_spelling(tmp_path, trigger):
    _workflow(tmp_path, "docs.yml", "Docs", f"  {trigger}:\n  push:\n")
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Docs",)))
    assert report.ok


def test_scan_workflows_check_fails_a_push_only_workflow_with_a_clear_message(tmp_path):
    _workflow(tmp_path, "docs.yml", "Docs", '  push:\n    branches: ["main"]\n')
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Docs",)))
    assert not report.ok
    assert len(report.problems) == 1
    problem = report.problems[0]
    assert "'Docs'" in problem
    assert "docs.yml" in problem
    assert "pull_request" in problem and "pull_request_target" in problem


def test_scan_workflows_check_reads_inline_and_bare_on_triggers(tmp_path):
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "push-only.yml").write_text("name: Push only\non: push\n")
    (directory / "bracketed.yml").write_text("name: Bracketed\non: [push, pull_request]\n")
    report = PrAutomation.check_scan_workflows(
        cfg(tmp_path, scan_workflows=("Push only", "Bracketed"))
    )
    assert len(report.problems) == 1
    assert "'Push only'" in report.problems[0]


def test_scan_workflows_check_ignores_a_workflow_file_with_no_name_field(tmp_path):
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "nameless.yml").write_text("on:\n  push:\n")
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Docs",)))
    assert report.ok


def test_scan_workflows_check_ignores_a_non_key_line_at_trigger_indentation(tmp_path):
    _workflow(tmp_path, "weird.yml", "Weird", "  push:\n  - not-a-trigger\n")
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Weird",)))
    assert not report.ok
    assert "'Weird'" in report.problems[0]


def test_scan_workflows_check_stops_reading_triggers_at_the_next_top_level_key(tmp_path):
    body = "  pull_request:\npermissions:\n  contents: read\n"
    _workflow(tmp_path, "trailing.yml", "Trailing", body)
    report = PrAutomation.check_scan_workflows(cfg(tmp_path, scan_workflows=("Trailing",)))
    assert report.ok


def test_a_workflow_with_no_trigger_block_reports_no_triggers():
    """A malformed or trigger-less workflow must report nothing rather than guess.

    Reporting a trigger it does not have would let a workflow that can never fire for a
    pull request pass the check — which is the exact silent merge lockout this validation
    exists to prevent.
    """
    assert (
        PrAutomation._workflow_triggers("name: CI\njobs:\n  build:\n    runs-on: ubuntu-latest\n")
        == set()
    )
    assert PrAutomation._workflow_triggers("") == set()
    # And one that does declare them is still read correctly.
    assert PrAutomation._workflow_triggers("on:\n  pull_request:\n  push:\n") == {
        "pull_request",
        "push",
    }


def test_the_evaluation_never_waits_on_the_job_computing_it(tmp_path: Path):
    """The rollup counted `Evaluate current head`, which is running while it counts.

    That makes the state permanently "pending" from inside its own run. It survived only
    because a later run saw the earlier evaluate completed — so it bit the moment no later
    run was coming: a pull request sat blocked with every check green, nothing failing and
    nothing to rerun, waiting on the job that was doing the waiting.
    """
    rollup = [
        check(name="CI"),
        check(name="Evaluate current head", status="IN_PROGRESS", conclusion=None),
        check(name="PR review / gate", status="IN_PROGRESS", conclusion=None),
    ]
    decision = PrAutomation.evaluate(
        pr(statusCheckRollup=rollup), cfg(tmp_path), expected_sha="abc"
    )
    # The point is not which state it reaches but that it stops waiting on itself: the
    # rollup is complete, so evaluation proceeds instead of reporting its own job pending.
    assert decision.state != "pending", decision.reason
    assert not decision.pending_checks


def test_every_job_this_workflow_publishes_is_excluded_from_its_own_rollup():
    """Pinned against the templates, so a job added later cannot start gating itself.

    The split renders two workflows; both count, and a canonical job name is enough —
    OWN_CHECKS covers each job under the evaluate and review workflow prefixes too."""
    published = set()
    for name in ("pr-evaluate.yml", "pr-review.yml"):
        text = (Action.WORKFLOWS / name).read_text(encoding="utf-8")
        published |= {
            line.split("name:", 1)[1].strip()
            for line in text.splitlines()
            if line.startswith("    name:")
        }
    assert published, "no job names parsed out of the split templates"
    missing = sorted(job for job in published if job not in PrAutomation.own_checks())
    assert not missing, f"these publish a check but are not excluded from the rollup: {missing}"


def test_a_gating_check_belongs_to_a_workflow_that_can_re_trigger_evaluation(tmp_path: Path):
    """`scan_workflows` is also the `workflow_run` trigger list, which is the trap.

    A workflow whose check gates but which is absent there can never announce that it
    finished. `Conventional Commits` was exactly that: its `enforce` check was counted,
    the last scan to complete fired the final evaluation, `enforce` finished after it, and
    nothing looked again.
    """
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    assert "Conventional Commits" in InfrastructureGhConfig.DEFAULT_SCAN_WORKFLOWS
    rendered = Action.render_workflow(Action.WORKFLOWS / "pr-evaluate.yml", cfg(tmp_path))
    triggers = next(line for line in rendered.splitlines() if line.strip().startswith("workflows:"))
    for workflow in InfrastructureGhConfig.DEFAULT_SCAN_WORKFLOWS:
        assert workflow in triggers, f"{workflow} gates but cannot re-trigger evaluation"


def test_a_superseded_runs_cancelled_jobs_do_not_block_the_gate():
    """Concurrency cancelling a superseded run is ordinary, not exceptional.

    Its jobs stay in the rollup as CANCELLED beside the successful jobs of the run that
    replaced them — same head, same names, two verdicts. Counting both read as "cancelled
    or stale checks require a rerun" and left the pull request blocked with nothing wrong
    and nothing to do but rerun a workflow that had already succeeded. Seen on
    vibey-gh #114, #117 and vibey-skills #62.
    """
    rollup = [
        {
            "name": "enforce",
            "status": "COMPLETED",
            "conclusion": "CANCELLED",
            "startedAt": "2026-08-27T16:05:51Z",
        },
        {
            "name": "enforce",
            "status": "COMPLETED",
            "conclusion": "SUCCESS",
            "startedAt": "2026-08-27T16:12:10Z",
        },
    ]
    kept = PrAutomation.newest_per_name(rollup)
    assert len(kept) == 1
    assert kept[0]["conclusion"] == "SUCCESS"

    # Rollup order is not guaranteed, so the newest must win from either direction.
    kept = PrAutomation.newest_per_name(list(reversed(rollup)))
    assert len(kept) == 1
    assert kept[0]["conclusion"] == "SUCCESS"


def test_a_newer_failure_is_never_masked_by_an_older_success():
    """The dedupe keeps the NEWEST run, not the happiest one. A check that passed and then
    failed on a rerun must read as failing, or this would hide real breakage."""
    rollup = [
        {
            "name": "CI",
            "status": "COMPLETED",
            "conclusion": "SUCCESS",
            "startedAt": "2026-08-27T10:00:00Z",
        },
        {
            "name": "CI",
            "status": "COMPLETED",
            "conclusion": "FAILURE",
            "startedAt": "2026-08-27T11:00:00Z",
        },
    ]
    kept = PrAutomation.newest_per_name(rollup)
    assert len(kept) == 1
    assert kept[0]["conclusion"] == "FAILURE"


def test_dedupe_keeps_distinct_checks_and_tolerates_missing_timestamps():
    """Different names are different checks and all survive. An entry with no timestamp
    sorts oldest, so a real result always displaces a placeholder rather than the reverse."""
    rollup = [
        {"name": "CI", "status": "COMPLETED", "conclusion": "SUCCESS"},
        {"name": "Provenance", "status": "COMPLETED", "conclusion": "SUCCESS"},
        {
            "name": "CI",
            "status": "COMPLETED",
            "conclusion": "FAILURE",
            "startedAt": "2026-08-27T11:00:00Z",
        },
    ]
    kept = {c["name"]: c for c in PrAutomation.newest_per_name(rollup)}
    assert set(kept) == {"CI", "Provenance"}
    assert kept["CI"]["conclusion"] == "FAILURE"


def test_a_finding_only_the_sovereign_lane_made_is_reviewed_again_never_repaired(tmp_path):
    """Local findings never trigger repair (#133). A split verdict persists whether the
    paid lane's half failed; when only the sovereign lane's did, the next evaluation of the
    same head reviews it again -- the behaviour it had while the local model was a fallback
    whose verdict was never recorded -- and spends no repair attempt."""
    config = cfg(tmp_path)
    green = pr(statusCheckRollup=[check()])
    local_only = AutomationState(
        "abc", "abc", review_sha="abc", review_passed=False, review_repairable=False
    )

    decision = PrAutomation.evaluate(green, config, expected_sha="abc", stored=local_only)

    assert decision.state == "review"
    assert "automated repair does not act on" in decision.reason
    assert decision.repair_attempt == 0

    # A paid finding in a split verdict repairs exactly like any other finding.
    paid = AutomationState(
        "abc", "abc", review_sha="abc", review_passed=False, review_repairable=True
    )
    assert PrAutomation.evaluate(green, config, expected_sha="abc", stored=paid).state == "repair"


def test_a_review_records_whether_its_failure_is_repairable():
    local = PrAutomation.updated_state(
        pr(), {"head_sha": "abc", "pass": False, "repairable": False}, kind="review"
    )
    assert local.review_passed is False and local.review_repairable is False

    paid = PrAutomation.updated_state(
        pr(), {"head_sha": "abc", "pass": False, "repairable": True}, kind="review"
    )
    assert paid.review_repairable is True

    # A review the paid lane answered whole carries no such field: the old reading stands.
    whole = PrAutomation.updated_state(pr(), {"head_sha": "abc", "pass": False}, kind="review")
    assert whole.review_repairable is None
    odd = PrAutomation.updated_state(pr(), {"head_sha": "abc", "repairable": "no"}, kind="review")
    assert odd.review_repairable is None

    # It survives the round trip through the state comment, and a repair clears it.
    assert PrAutomation.parse_state([{"body": PrAutomation.state_body(local, "x")}]) == local
    repaired = PrAutomation.updated_state(
        pr(comments=[PrAutomation.state_body(local, "x")]), {"head_sha": "def"}, kind="repair"
    )
    assert repaired.review_repairable is None


def test_a_self_heal_clears_the_recorded_repairability(tmp_path):
    state = AutomationState(
        "abc", "abc", attempts=3, review_sha="abc", review_passed=False, review_repairable=False
    )
    exhausted = [{"name": PrAutomation.EXHAUSTED_LABEL}]
    current = pr(labels=exhausted, comments=[{"body": PrAutomation.state_body(state, "x")}])
    saved: list = []
    forge = RecordingForge(
        change_request_with_thread=(current, ""),
        update_comment=lambda comment, body: (saved.append(body) or True, ""),
        remove_label=(True, ""),
    )
    assert PrAutomation.self_heal(12, GhConfig(root=tmp_path, owner="owner"), forge=forge)["healed"]
    cleared = PrAutomation.parse_state([saved[0]])
    assert cleared is not None and cleared.review_repairable is None


def test_a_split_review_headlines_both_lanes_summaries():
    """The diff half's `summary` is the sovereign lane's words and `wider_summary` the paid
    lane's; the state comment's headline carries both. A review answered whole reads as it
    always did."""
    written: list = []
    forge = RecordingForge(
        change_request_with_thread=(pr(), ""),
        comment_on_change_request=lambda number, body: (written.append(body) or True, ""),
    )
    split = {"head_sha": "abc", "summary": "Diff fine.", "wider_summary": "Docs fine."}
    PrAutomation.record(12, split, "review", forge=forge)
    PrAutomation.record(12, {"head_sha": "abc", "summary": "Whole review."}, "review", forge=forge)
    PrAutomation.record(12, {"head_sha": "abc"}, "review", forge=forge)

    assert [body.splitlines()[-1] for body in written] == [
        "Diff fine. Docs fine.",
        "Whole review.",
        "Recorded review for `abc`.",
    ]


def test_the_sovereign_job_and_its_old_name_are_both_our_own_checks():
    """Renamed when it started going first; a pre-upgrade run's check on the same head
    must still be recognised as this workflow's own bookkeeping, not as a scan."""
    assert "Sovereign diff review" in PrAutomation.OWN_JOBS
    assert "Local review fallback" in PrAutomation.OWN_JOBS
    assert "PR automation / Sovereign diff review" in PrAutomation.own_checks()


def test_the_cli_composes_the_full_review_envelope(capsys):
    import json

    from vibey.cli.gh.services.cli import Cli
    from vibey.infrastructure.gh.services.review_contract import ReviewContract

    paid = {name: True for name in ReviewContract.review_contract().requires_wider_context}
    paid["findings"] = []
    code = Cli.main(
        [
            "pr-automation",
            "combine",
            "--paid",
            json.dumps(paid),
            "--half",
            "full",
            "--head-sha",
            "abc",
        ]
    )
    assert code == 0
    assert json.loads(capsys.readouterr().out)["verdict"]["head_sha"] == "abc"


def test_ready_draft_raises_the_forges_problem(tmp_path):
    missing = "the GitHub CLI (`gh`) is not installed"
    unread = RecordingForge(change_request_with_thread=(None, missing))
    with pytest.raises(RuntimeError) as raised:
        PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=unread)
    assert str(raised.value) == missing
    assert not any(call[0] == "mark_ready" for call in unread.calls)

    draft = pr(isDraft=True, isCrossRepository=False, statusCheckRollup=[check()])
    refused = RecordingForge(
        change_request_with_thread=(draft, ""),
        mark_ready=(False, "HTTP 403"),
    )
    with pytest.raises(RuntimeError) as raised:
        PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=refused)
    assert str(raised.value) == "could not mark PR ready: HTTP 403"


def test_self_heal_binds_before_removing_the_label(tmp_path):
    exhausted = pr(labels=[{"name": PrAutomation.EXHAUSTED_LABEL}])
    forge = RecordingForge(
        change_request_with_thread=(exhausted, ""),
        comment_on_change_request=(True, ""),
        remove_label=(True, ""),
    )
    assert PrAutomation.self_heal(12, GhConfig(root=tmp_path), forge=forge)["healed"]
    tail = [call for call in forge.calls if call[0] in {"for_repository", "remove_label"}]
    assert tail[-2:] == [
        ("for_repository", "o/r"),
        ("remove_label", 12, PrAutomation.EXHAUSTED_LABEL),
    ]

    # The state is persisted first (one binding inside `upsert_state`); the label removal
    # then binds on its own, and a forge that cannot name the repository by then stops it.
    names = iter([("o/r", ""), ("", "no repository")])
    nameless = RecordingForge(
        change_request_with_thread=(exhausted, ""),
        comment_on_change_request=(True, ""),
        repository_name=lambda: next(names),
    )
    with pytest.raises(RuntimeError, match="no repository"):
        PrAutomation.self_heal(12, GhConfig(root=tmp_path), forge=nameless)
    assert not any(call[0] == "remove_label" for call in nameless.calls)


def test_exhausted_listing_raises_when_the_forge_cannot_list(tmp_path):
    config = GhConfig(root=tmp_path)
    down = RecordingForge(labelled_open_change_request_numbers=((), "the forge is down"))
    with pytest.raises(RuntimeError, match="the forge is down"):
        PrAutomation.exhausted_pull_requests(config, forge=down)
    nameless = RecordingForge(repository_name=("", "no repository"))
    with pytest.raises(RuntimeError, match="no repository"):
        PrAutomation.exhausted_pull_requests(config, forge=nameless)
    assert not any(call[0] == "labelled_open_change_request_numbers" for call in nameless.calls)


def test_ensure_labels_updates_existing_definitions():
    forge = RecordingForge(create_label=(True, ""))
    PrAutomation.ensure_labels(forge=forge)
    definitions = [
        (
            PrAutomation.EXTERNAL_REPAIR_LABEL,
            "5319E7",
            "Repository-owned continuation of a fork PR",
        ),
        (PrAutomation.REPAIRING_LABEL, "FBCA04", "Automated scan repair is in progress"),
        (PrAutomation.EXHAUSTED_LABEL, "D93F0B", "Automated repair budget is exhausted"),
        (PrAutomation.BLOCKED_LABEL, "B60205", "Automation requires repository-operator action"),
    ]
    forced = ("update_existing", True)
    expected = [
        ("create_label", name, ("colour", colour), ("description", text), forced)
        for name, colour, text in definitions
    ]
    assert [call for call in forge.calls if call[0] == "create_label"] == expected
    assert not any(call[0] == "for_repository" for call in forge.calls)


def test_ready_draft_on_github_is_todays_argv(tmp_path, fake_gh):
    fields = (
        "number,title,state,isDraft,mergeable,mergeStateStatus,reviewDecision,"
        "statusCheckRollup,author,labels,comments,headRefOid,headRefName,headRepository,"
        "headRepositoryOwner,isCrossRepository,baseRefName,body"
    )
    draft = pr(isDraft=True, isCrossRepository=False, statusCheckRollup=[check()])
    view = ["pr", "view", "12", "--json", fields]
    fake_gh.script({" ".join(view): {"out": json.dumps(draft)}, "pr ready 12": {}})
    result = PrAutomation.ready_draft(12, "abc", cfg(tmp_path), forge=GitHubForge(root=tmp_path))
    assert result["promoted"] is True
    cwd = str(tmp_path.resolve())
    expected = [
        {"argv": view, "cwd": cwd, "stdin": None},
        {"argv": ["pr", "ready", "12"], "cwd": cwd, "stdin": None},
    ]
    assert fake_gh.invocations() == expected
