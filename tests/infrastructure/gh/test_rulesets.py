# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reconciling repository rulesets from `.vibey-gh.toml`.

The policy half — building a desired ruleset and comparing it against a fetched one — is
pure and has no I/O, so it is tested directly and exhaustively. The GitHub adapters are
tested the same way `vibey.infrastructure.gh.services.reconcile` tests them: `subprocess.run` monkeypatched to a
recorder, never a real network call.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

import vibey.infrastructure.gh.services.diff as rs
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig
from vibey.infrastructure.gh.models.rulesets_config import RulesetsConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.diff import Diff
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.ruleset_config_interface import (
    RulesetConfigInterface,
)
from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig


def completed(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


def policy(**changes) -> RulesetConfig:
    value = dict(required_checks=("CI", "Docs"), required_approvals=1)
    value.update(changes)
    return RulesetConfig(**value)


# ------------------------------------------------------------------------ configuration


@pytest.mark.parametrize("field", ["allow_force_pushes", "allow_deletions"])
def test_force_pushes_and_deletions_can_never_be_allowed(field):
    with pytest.raises(ValueError, match="must not be true for a permanent branch"):
        RulesetConfig(**{field: True})


@pytest.mark.parametrize("value", [-1, 7])
def test_required_approvals_is_bounded(value):
    with pytest.raises(ValueError, match="between 0 and 6"):
        RulesetConfig(required_approvals=value)


def test_required_checks_must_be_unique_and_nonempty():
    with pytest.raises(ValueError, match="unique"):
        RulesetConfig(required_checks=("CI", "CI"))
    with pytest.raises(ValueError, match="non-empty"):
        RulesetConfig(required_checks=("CI", " "))


# ------------------------------------------------------------------------- merge queue


@pytest.mark.parametrize(
    "changes, match",
    [
        (dict(merge_method="FAST_FORWARD"), "merge_method must be one of"),
        (dict(grouping_strategy="ANYGREEN"), "grouping_strategy must be one of"),
        (dict(check_response_timeout_minutes=0), "between 1 and 360"),
        (dict(check_response_timeout_minutes=361), "between 1 and 360"),
        (dict(max_entries_to_build=0), "between 1 and 100"),
        (dict(max_entries_to_merge=101), "between 1 and 100"),
        (dict(min_entries_to_merge=0), "between 1 and 100"),
        (dict(min_entries_to_merge_wait_minutes=-1), "between 0 and 360"),
        (dict(min_entries_to_merge=5, max_entries_to_merge=2), "must not exceed"),
    ],
)
def test_a_merge_queue_refuses_a_value_the_forge_would_reject(changes, match):
    """Refused at load, not at merge. GitHub rejects these too, but it does so once per
    queued pull request and on the far side of a push; here it costs one error, once."""
    with pytest.raises(ValueError, match=match):
        MergeQueueConfig(**changes)


def test_a_queue_that_makes_merge_commits_cannot_sit_under_linear_history():
    """Two declarations that cannot both be honoured. `require_linear_history` forbids the
    merge commit `merge_method = "MERGE"` exists to create, so the pair is not a strict
    policy -- it is a queue that can never merge anything. Refusing the combination is
    cheaper than discovering it one blocked pull request at a time."""
    with pytest.raises(ValueError, match="conflicts with require_linear_history"):
        RulesetConfig(
            require_linear_history=True,
            merge_queue=MergeQueueConfig(enabled=True, merge_method="MERGE"),
        )
    # The same queue is fine where linear history is not demanded, and while it is off.
    RulesetConfig(
        require_linear_history=False,
        merge_queue=MergeQueueConfig(enabled=True, merge_method="MERGE"),
    )
    RulesetConfig(require_linear_history=True, merge_queue=MergeQueueConfig(merge_method="MERGE"))


def test_no_merge_queue_rule_is_declared_until_a_repository_asks_for_one():
    """Default-off is the whole safety property: upgrading the tool must not change when
    anybody's merges happen."""
    assert all(rule["type"] != Diff.MERGE_QUEUE for rule in Diff.desired_rules(policy()))


def test_a_declared_queue_renders_every_parameter_github_requires():
    """All seven are required by the API, so all seven are sent. A partial payload is
    rejected wholesale, which would look like a reconciliation bug rather than a gap."""
    rules = Diff.desired_rules(policy(merge_queue=MergeQueueConfig(enabled=True)))
    queue = next(rule for rule in rules if rule["type"] == Diff.MERGE_QUEUE)
    assert queue["parameters"] == {
        "check_response_timeout_minutes": 60,
        "grouping_strategy": "ALLGREEN",
        "max_entries_to_build": 5,
        "max_entries_to_merge": 5,
        "merge_method": "SQUASH",
        "min_entries_to_merge": 1,
        "min_entries_to_merge_wait_minutes": 5,
    }


def test_each_branch_queue_loads_from_toml_and_keeps_its_own_merge_style(tmp_path: Path):
    """The release branch is promoted by a rebase and the integration branch takes a
    squash, so one default would be wrong for one of them. Every key is overridable."""
    (tmp_path / ".vibey-gh.toml").write_text(
        "[rulesets.integration.merge_queue]\n"
        "enabled = true\n"
        "grouping_strategy = 'HEADGREEN'\n"
        "max_entries_to_merge = 10\n"
        "min_entries_to_merge_wait_minutes = 0\n"
        "\n"
        "[rulesets.release.merge_queue]\n"
        "enabled = true\n",
        encoding="utf-8",
    )
    cfg = InfrastructureGhConfig.load_config(tmp_path)

    integration = cfg.rulesets.integration.merge_queue
    assert integration.enabled and integration.merge_method == "SQUASH"
    assert integration.grouping_strategy == "HEADGREEN"
    assert integration.max_entries_to_merge == 10
    assert integration.min_entries_to_merge_wait_minutes == 0
    # untouched keys keep their defaults rather than becoming zero
    assert integration.check_response_timeout_minutes == 60

    release = cfg.rulesets.release.merge_queue
    assert release.enabled and release.merge_method == "REBASE"


@pytest.mark.parametrize("actor", ["nocolon", "Team:", ":5", "RepositoryRole:abc"])
def test_bypass_actors_must_be_type_colon_numeric_id(actor):
    with pytest.raises(ValueError, match="malformed"):
        RulesetConfig(bypass_actors=(actor,))


def test_an_empty_bypass_actor_is_rejected_as_nonempty_before_format():
    with pytest.raises(ValueError, match="non-empty"):
        RulesetConfig(bypass_actors=("",))


@pytest.mark.parametrize("actor", ["OrganizationAdmin", "DeployKey"])
def test_an_actor_type_with_no_id_is_accepted_and_sends_a_null_id(actor):
    """Not every bypass actor has a numeric id.

    The rulesets API identifies `OrganizationAdmin` and `DeployKey` by type alone --
    it returns `actor_id: null` for them and rejects an id. Requiring `<type>:<id>`
    for everything made a live ruleset inexpressible: vibey's own bypass list is
    `OrganizationAdmin` plus `RepositoryRole:5`, and the first half could not be
    written down at all.
    """
    cfg = RulesetConfig(bypass_actors=(actor,))
    assert cfg.bypass_actors == (actor,)
    assert Diff.bypass_actor_payload(cfg.bypass_actors) == [
        {"actor_id": None, "actor_type": actor, "bypass_mode": "always"}
    ]


def test_an_idless_actor_type_given_an_id_is_rejected():
    """The API rejects it, so the config should say so rather than pass it through."""
    with pytest.raises(ValueError, match="takes no id"):
        RulesetConfig(bypass_actors=("OrganizationAdmin:1",))


def test_the_two_actor_shapes_mix_in_one_list():
    cfg = RulesetConfig(bypass_actors=("OrganizationAdmin", "RepositoryRole:5"))
    assert Diff.bypass_actor_payload(cfg.bypass_actors) == [
        {"actor_id": None, "actor_type": "OrganizationAdmin", "bypass_mode": "always"},
        {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"},
    ]


def test_a_well_formed_bypass_actor_is_accepted():
    cfg = RulesetConfig(bypass_actors=("RepositoryRole:5",))
    assert cfg.bypass_actors == ("RepositoryRole:5",)


def test_rulesets_are_enabled_and_defaulted_without_any_configuration(tmp_path):
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.rulesets.enabled is True
    assert cfg.rulesets.integration.required_approvals == 0
    assert cfg.rulesets.release.required_approvals == 1
    assert "PR evaluate / gate" in cfg.rulesets.integration.required_checks
    assert "PR review / gate" in cfg.rulesets.integration.required_checks
    assert cfg.rulesets.release.required_checks == (
        "Provenance",
        "Analyze Python",
        "Documentation contract",
    )


def template_check_names() -> set[str]:
    """Every check-run name the bundled workflow templates can produce.

    A check run is named for its job, except when the workflow is triggered by
    `workflow_run`, where GitHub prefixes it with the workflow's name — so both spellings
    count. Rendered first: every workflow name is configurable, so a raw template carries
    `__VIBEY_GH_WF_*__` where its name goes. Parsed with `re` rather than a YAML library
    because the rendered text still carries other placeholders and the test suite takes no
    new dependency.
    """
    names: set[str] = set()
    for path in sorted((Path(rs.__file__).parent.parent / "templates" / "workflows").glob("*.yml")):
        text = Action.render_workflow(path, GhConfig(root=Path(".")))
        workflow = re.search(r"(?m)^name: *(.+)$", text)
        workflow_name = workflow.group(1).strip().strip("\"'") if workflow else ""
        for job in re.findall(r"(?m)^    name: *(.+)$", text):
            job_name = job.strip().strip("\"'")
            names.add(job_name)
            names.add(f"{workflow_name} / {job_name}")
    return names


@pytest.mark.parametrize(
    "checks",
    [
        InfrastructureGhConfig.DEFAULT_INTEGRATION_RULESET_CHECKS,
        InfrastructureGhConfig.DEFAULT_RELEASE_RULESET_CHECKS,
    ],
    ids=["integration", "release"],
)
def test_every_default_required_check_is_a_job_a_bundled_template_renders(checks):
    """The invariant the original defaults broke, pinned so it cannot break again.

    A required status check names a *check run*, not a workflow. The defaults were once
    built from `DEFAULT_SCAN_WORKFLOWS`, so they required "CI", "Docs", and "API drift
    (Cloud Agents OpenAPI)" — workflow names with no job behind them. Nothing reported
    them, and every merge to the protected branch was refused with no way through, since a
    ruleset never exempts administrators on its own. Overlap with a workflow name is fine
    where a job genuinely shares it, which is why this checks membership rather than
    disjointness: "Provenance" is both, and legitimately so.
    """
    renderable = template_check_names()
    assert renderable, "no job names parsed out of the bundled templates"
    assert set(checks) <= renderable, f"cannot ever report: {sorted(set(checks) - renderable)}"


def test_the_default_bypass_keeps_a_stuck_branch_recoverable(tmp_path):
    """Without this, a check that stops reporting is unrecoverable except by hand.

    Classic branch protection had an "include administrators" toggle that defaulted to
    off; a ruleset has no equivalent, so an empty bypass list means nobody — owner
    included — can merge past a check that will never arrive.
    """
    assert RulesetConfig().bypass_actors == ("RepositoryRole:5",)
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.rulesets.integration.bypass_actors == ("RepositoryRole:5",)
    assert cfg.rulesets.release.bypass_actors == ("RepositoryRole:5",)


def test_a_toml_rulesets_block_overrides_the_defaults(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        "[rulesets]\n"
        "enabled = false\n"
        "[rulesets.integration]\n"
        'required_checks = ["CI"]\n'
        "required_approvals = 2\n"
        'bypass_actors = ["RepositoryRole:5"]\n'
        "[rulesets.release]\n"
        "require_signed_commits = true\n"
    )
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.rulesets.enabled is False
    assert cfg.rulesets.integration.required_checks == ("CI",)
    assert cfg.rulesets.integration.required_approvals == 2
    assert cfg.rulesets.integration.bypass_actors == ("RepositoryRole:5",)
    assert cfg.rulesets.release.require_signed_commits is True
    # An overridden section still keeps every other field's own default.
    assert cfg.rulesets.release.required_approvals == 1


def test_loading_rejects_a_configured_deletion_or_force_push_allowance(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text("[rulesets.release]\nallow_deletions = true\n")
    with pytest.raises(ValueError, match="allow_deletions must not be true"):
        InfrastructureGhConfig.load_config(tmp_path)


# -------------------------------------------------------------------------------- policy


def test_desired_rules_always_blocks_deletion_and_force_pushes():
    rules = Diff.desired_rules(policy())
    types = [rule["type"] for rule in rules]
    assert Diff.DELETION in types and Diff.NON_FAST_FORWARD in types


def test_linear_history_and_signatures_are_each_independently_optional():
    both_off = Diff.desired_rules(
        policy(require_linear_history=False, require_signed_commits=False)
    )
    assert Diff.LINEAR_HISTORY not in [r["type"] for r in both_off]
    assert Diff.SIGNATURES not in [r["type"] for r in both_off]

    both_on = Diff.desired_rules(policy(require_linear_history=True, require_signed_commits=True))
    types = [r["type"] for r in both_on]
    assert Diff.LINEAR_HISTORY in types and Diff.SIGNATURES in types


def test_pull_request_rule_carries_approvals_and_conversation_resolution():
    both = policy(required_approvals=0, require_conversation_resolution=True)
    rule = next(r for r in Diff.desired_rules(both) if r["type"] == Diff.PULL_REQUEST)
    assert rule["parameters"]["required_approving_review_count"] == 0
    assert rule["parameters"]["required_review_thread_resolution"] is True


def test_code_owner_review_is_off_unless_declared_and_on_when_it_is():
    """It was a literal `False` in the payload, so no repository could ask for it (#213).
    The default stays off: with a CODEOWNERS file it blocks every pull request touching an
    owned path until that owner approves, which an upgrade must never switch on."""
    default = next(r for r in Diff.desired_rules(policy()) if r["type"] == Diff.PULL_REQUEST)
    assert default["parameters"]["require_code_owner_review"] is False
    declared = policy(require_code_owner_review=True)
    rule = next(r for r in Diff.desired_rules(declared) if r["type"] == Diff.PULL_REQUEST)
    assert rule["parameters"]["require_code_owner_review"] is True


def test_code_owner_review_loads_per_branch_from_toml(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        "[rulesets.integration]\nrequire_code_owner_review = true\n"
    )
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.rulesets.integration.require_code_owner_review is True
    assert cfg.rulesets.release.require_code_owner_review is False


def test_status_checks_rule_is_omitted_when_no_checks_are_declared():
    rules = Diff.desired_rules(policy(required_checks=()))
    assert Diff.STATUS_CHECKS not in [r["type"] for r in rules]


def test_status_checks_rule_carries_every_configured_context():
    rules = Diff.desired_rules(policy(required_checks=("CI", "Docs")))
    rule = next(r for r in rules if r["type"] == Diff.STATUS_CHECKS)
    assert rule["parameters"]["required_status_checks"] == [
        {"context": "CI"},
        {"context": "Docs"},
    ]
    assert rule["parameters"]["strict_required_status_checks_policy"] is True


def test_bypass_actor_payload_splits_type_and_numeric_id():
    payload = Diff.bypass_actor_payload(("RepositoryRole:5", "Team:12"))
    assert payload == [
        {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"},
        {"actor_id": 12, "actor_type": "Team", "bypass_mode": "always"},
    ]


def test_build_ruleset_names_targets_and_conditions_the_payload():
    payload = Diff.build_ruleset("develop", policy())
    assert payload["name"] == "vibey-gh: develop"
    assert payload["target"] == "branch"
    assert payload["enforcement"] == "active"
    assert payload["conditions"] == {"ref_name": {"include": ["refs/heads/develop"], "exclude": []}}


# ------------------------------------------------------------------------------ diffing


def test_a_missing_ruleset_is_always_reported_changed_with_no_unexpected_rules():
    desired = Diff.build_ruleset("develop", policy())
    result = Diff.diff_ruleset(desired, None)
    assert result.changed and result.unexpected_rules == ()
    assert result.payload == desired


def test_an_identical_existing_ruleset_reports_no_drift():
    desired = Diff.build_ruleset("develop", policy())
    existing = {**desired, "id": 1}
    result = Diff.diff_ruleset(desired, existing)
    assert not result.changed
    assert result.unexpected_rules == ()


def test_a_changed_rule_parameter_is_reported_as_drift():
    desired = Diff.build_ruleset("develop", policy(required_approvals=1))
    existing = {**desired, "id": 1, "rules": Diff.desired_rules(policy(required_approvals=0))}
    result = Diff.diff_ruleset(desired, existing)
    assert result.changed


def test_an_unmentioned_existing_rule_is_preserved_and_reported_not_deleted():
    desired = Diff.build_ruleset("develop", policy())
    extra_rule = {"type": "creation"}
    existing = {**desired, "id": 1, "rules": [*desired["rules"], extra_rule]}
    result = Diff.diff_ruleset(desired, existing)
    assert not result.changed  # every declared rule already matches
    assert result.unexpected_rules == ("creation",)
    assert extra_rule in result.payload["rules"]
    # The desired rules are present too — nothing declared was dropped.
    for rule in desired["rules"]:
        assert rule in result.payload["rules"]


def test_bypass_actor_drift_is_detected_independent_of_list_order():
    desired = Diff.build_ruleset("develop", policy(bypass_actors=("Team:1", "RepositoryRole:2")))
    reordered = [
        {"actor_id": 2, "actor_type": "RepositoryRole", "bypass_mode": "always"},
        {"actor_id": 1, "actor_type": "Team", "bypass_mode": "always"},
    ]
    existing = {**desired, "id": 1, "bypass_actors": reordered}
    assert not Diff.diff_ruleset(desired, existing).changed

    existing_missing_one = {**desired, "id": 1, "bypass_actors": reordered[:1]}
    assert Diff.diff_ruleset(desired, existing_missing_one).changed


def test_bypass_actor_diff_accepts_github_type_only_null_ids():
    desired = Diff.build_ruleset("develop", policy(bypass_actors=("OrganizationAdmin",)))
    existing = {
        **desired,
        "id": 1,
        "bypass_actors": [{**desired["bypass_actors"][0], "actor_id": None}],
    }
    assert not Diff.diff_ruleset(desired, existing).changed


def test_target_enforcement_and_conditions_drift_are_each_detected():
    desired = Diff.build_ruleset("develop", policy())
    assert Diff.diff_ruleset(desired, {**desired, "id": 1, "target": "tag"}).changed
    assert Diff.diff_ruleset(desired, {**desired, "id": 1, "enforcement": "disabled"}).changed
    assert Diff.diff_ruleset(
        desired, {**desired, "id": 1, "conditions": {"ref_name": {"include": [], "exclude": []}}}
    ).changed


# -------------------------------------------------------------------------- gh adapters


def test_api_raises_with_the_apis_own_reason_on_failure(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(1, err="422 already exists"))
    with pytest.raises(RuntimeError, match="422 already exists"):
        Diff._api("repos/o/r/rulesets")


def test_api_returns_none_for_an_empty_body(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: completed(out=""))
    assert Diff._api("repos/o/r/rulesets/1", "--method", "DELETE") is None


def test_fetch_ruleset_refetches_the_named_entry_by_id_for_its_rules(monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    calls = []

    def fake_api(*args, input_json=None):
        calls.append(args)
        if args == ("repos/o/r/rulesets",):
            return [{"id": 1, "name": "other"}, {"id": 2, "name": "vibey-gh: develop"}]
        if args == ("repos/o/r/rulesets/2",):
            return {"id": 2, "name": "vibey-gh: develop", "rules": []}
        raise AssertionError(f"unexpected call: {args}")

    monkeypatch.setattr(Diff, "_api", fake_api)
    found = Diff.fetch_ruleset("vibey-gh: develop")
    assert found == {"id": 2, "name": "vibey-gh: develop", "rules": []}


def test_fetch_ruleset_end_to_end_through_the_real_gh_adapter(monkeypatch):
    """Exercises the real `_api`, not a stand-in, including a genuine non-empty response."""
    monkeypatch.setenv("GH_REPO", "o/r")

    def run(args, **kwargs):
        if args[-1] == "repos/o/r/rulesets":
            return completed(out=json.dumps([{"id": 2, "name": "vibey-gh: develop"}]))
        if args[-1] == "repos/o/r/rulesets/2":
            return completed(out=json.dumps({"id": 2, "name": "vibey-gh: develop", "rules": []}))
        raise AssertionError(f"unexpected gh invocation: {args}")

    monkeypatch.setattr(subprocess, "run", run)
    found = Diff.fetch_ruleset("vibey-gh: develop")
    assert found == {"id": 2, "name": "vibey-gh: develop", "rules": []}


def test_fetch_ruleset_returns_none_when_no_ruleset_has_that_name(monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    monkeypatch.setattr(Diff, "_api", lambda *a, **k: [{"id": 1, "name": "other"}])
    assert Diff.fetch_ruleset("vibey-gh: develop") is None


def test_create_and_update_ruleset_post_the_payload_as_json(monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda args, **k: calls.append((args, k)) or completed())
    Diff.create_ruleset({"name": "x"})
    args, kwargs = calls[0]
    assert args[:2] == ["gh", "api"] and "repos/o/r/rulesets" in args and "POST" in args
    assert json.loads(kwargs["input"]) == {"name": "x"}

    Diff.update_ruleset(7, {"name": "x"})
    args, kwargs = calls[1]
    assert "repos/o/r/rulesets/7" in args and "PUT" in args


# ----------------------------------------------------------------- orchestration


def test_reconcile_one_creates_when_nothing_exists(monkeypatch):
    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: None)
    created = []
    monkeypatch.setattr(Diff, "create_ruleset", lambda payload: created.append(payload))
    outcome = Diff.reconcile_one("develop", policy())
    assert outcome["changed"] and outcome["applied"] and created
    assert outcome["ruleset"] == "vibey-gh: develop"
    assert outcome["unexpected_rules"] == []


def test_reconcile_one_is_a_noop_when_nothing_has_drifted(monkeypatch):
    desired = Diff.build_ruleset("develop", policy())
    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: {**desired, "id": 9})
    monkeypatch.setattr(
        Diff, "update_ruleset", lambda rid, payload: pytest.fail("nothing drifted; must not update")
    )
    monkeypatch.setattr(
        Diff, "create_ruleset", lambda payload: pytest.fail("must not create when it exists")
    )
    outcome = Diff.reconcile_one("develop", policy())
    assert not outcome["changed"] and not outcome["applied"]


def test_reconcile_one_updates_the_existing_ruleset_by_id_when_drifted(monkeypatch):
    desired = Diff.build_ruleset("develop", policy(required_approvals=1))
    stale = {**desired, "id": 9, "rules": Diff.desired_rules(policy(required_approvals=0))}
    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: stale)
    updated = []
    monkeypatch.setattr(Diff, "update_ruleset", lambda rid, payload: updated.append((rid, payload)))
    monkeypatch.setattr(
        Diff, "create_ruleset", lambda payload: pytest.fail("must not create when it exists")
    )
    outcome = Diff.reconcile_one("develop", policy(required_approvals=1))
    assert outcome["changed"] and outcome["applied"]
    assert updated and updated[0][0] == 9


def test_a_dry_run_never_creates_or_updates_anything(monkeypatch):
    def exploded(*a, **k):
        pytest.fail("dry run must not apply anything")

    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: None)
    monkeypatch.setattr(Diff, "create_ruleset", exploded)
    monkeypatch.setattr(Diff, "update_ruleset", exploded)
    outcome = Diff.reconcile_one("develop", policy(), dry_run=True)
    assert outcome["changed"] and not outcome["applied"]


def test_a_refused_ruleset_raises_rather_than_skipping_silently(monkeypatch):
    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: None)

    def refused(payload):
        raise RuntimeError("422 required status check contexts must be unique")

    monkeypatch.setattr(Diff, "create_ruleset", refused)
    with pytest.raises(RuntimeError, match="must be unique"):
        Diff.reconcile_one("develop", policy())


def test_reconcile_covers_the_integration_and_release_branches(monkeypatch, tmp_path):
    cfg = GhConfig(
        root=tmp_path,
        integration_branch="develop",
        release_branch="main",
        rulesets=RulesetsConfig(integration=policy(), release=policy(required_approvals=2)),
    )
    seen = []

    def record(branch, p, dry_run=False):
        seen.append((branch, p, dry_run))
        return {}

    monkeypatch.setattr(Diff, "reconcile_one", record)
    Diff.reconcile(cfg, dry_run=True)
    assert seen == [
        ("develop", cfg.rulesets.integration, True),
        ("main", cfg.rulesets.release, True),
    ]


def test_reconcile_is_a_noop_when_disabled(monkeypatch, tmp_path):
    cfg = GhConfig(root=tmp_path, rulesets=RulesetsConfig(enabled=False))
    monkeypatch.setattr(
        Diff, "reconcile_one", lambda *a, **k: pytest.fail("disabled must reconcile nothing")
    )
    assert Diff.reconcile(cfg) == []


def test_a_request_body_is_actually_sent(monkeypatch):
    """`gh api` ignores stdin unless told to read it.

    Every ruleset reconciliation failed in production with HTTP 422 "data cannot be null"
    while the payload it had built was perfectly good — it simply never left the process.
    """
    import subprocess

    captured: list = []

    def run(command, **kwargs):
        captured.append((command, kwargs.get("input")))
        return subprocess.CompletedProcess(command, 0, "{}", "")

    monkeypatch.setattr(subprocess, "run", run)
    Diff._api("repos/o/r/rulesets", "--method", "POST", input_json={"name": "x"})
    command, sent = captured[0]
    assert "--input" in command and command[command.index("--input") + 1] == "-"
    assert sent and '"name": "x"' in sent

    # A read needs no body and must not claim to have one.
    captured.clear()
    Diff._api("repos/o/r/rulesets")
    assert "--input" not in captured[0][0]


# ----------------------------------------------------------------- allowed merge methods


def test_no_merge_method_restriction_is_sent_until_one_is_declared():
    """An upgrade must never narrow an adopter's merges: absent, the forge's default (every
    method the repository allows) stands."""
    rule = next(r for r in Diff.desired_rules(policy()) if r["type"] == Diff.PULL_REQUEST)
    assert "allowed_merge_methods" not in rule["parameters"]


def test_a_declared_merge_method_restriction_is_sent_on_the_pull_request_rule():
    rule = next(
        r
        for r in Diff.desired_rules(policy(allowed_merge_methods=("rebase",)))
        if r["type"] == Diff.PULL_REQUEST
    )
    assert rule["parameters"]["allowed_merge_methods"] == ["rebase"]


@pytest.mark.parametrize(
    "methods, match",
    [
        (("fast-forward",), "must be among merge, squash, rebase"),
        (("rebase", "rebase"), "unique"),
        (("",), "non-empty"),
    ],
)
def test_allowed_merge_methods_are_validated(methods, match):
    with pytest.raises(ValueError, match=match):
        policy(allowed_merge_methods=methods)


def test_a_queue_may_not_merge_by_a_method_the_branch_refuses():
    with pytest.raises(ValueError, match="not among rulesets.allowed_merge_methods"):
        policy(
            allowed_merge_methods=("rebase",),
            merge_queue=MergeQueueConfig(enabled=True, merge_method="SQUASH"),
        )
    policy(
        allowed_merge_methods=("squash",),
        merge_queue=MergeQueueConfig(enabled=True, merge_method="SQUASH"),
    )
    # An undeclared queue says nothing about merges, so any restriction is compatible.
    policy(allowed_merge_methods=("rebase",), merge_queue=MergeQueueConfig(merge_method="SQUASH"))


def test_allowed_merge_methods_load_per_branch_from_toml(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[rulesets.release]\nallowed_merge_methods = ["rebase"]\n', encoding="utf-8"
    )
    loaded = InfrastructureGhConfig.load_config(tmp_path).rulesets
    assert loaded.release.allowed_merge_methods == ("rebase",)
    assert loaded.integration.allowed_merge_methods == ()


# ------------------------------------------------------- comparing what the forge echoes


def test_parameters_the_forge_adds_on_its_own_are_not_drift():
    """The forge answers with parameters nobody sent. Compared whole, every ruleset read
    back as drifted on every run, and a drift check that is always red is never read."""
    desired = Diff.build_ruleset("develop", policy(allowed_merge_methods=("squash", "rebase")))
    existing = json.loads(json.dumps({**desired, "id": 1}))
    for rule in existing["rules"]:
        rule.setdefault("parameters", {})["added_by_the_forge"] = True
        if rule["type"] == Diff.PULL_REQUEST:
            rule["parameters"]["allowed_merge_methods"] = ["rebase", "squash"]
        if rule["type"] == Diff.STATUS_CHECKS:
            checks = rule["parameters"]["required_status_checks"]
            rule["parameters"]["required_status_checks"] = [
                {**check, "integration_id": 1} for check in reversed(checks)
            ]
    assert not Diff.diff_ruleset(desired, existing).changed


@pytest.mark.parametrize(
    "rule_type, key, value",
    [
        (Diff.STATUS_CHECKS, "required_status_checks", [{"context": "CI"}]),
        (Diff.PULL_REQUEST, "allowed_merge_methods", ["merge"]),
    ],
)
def test_a_declared_list_that_differs_is_drift(rule_type, key, value):
    desired = Diff.build_ruleset("develop", policy(allowed_merge_methods=("rebase",)))
    existing = json.loads(json.dumps({**desired, "id": 1}))
    next(r for r in existing["rules"] if r["type"] == rule_type)["parameters"][key] = value
    assert Diff.diff_ruleset(desired, existing).changed


def test_a_declared_rule_missing_from_the_forge_is_drift():
    desired = Diff.build_ruleset("develop", policy())
    existing = {
        **desired,
        "id": 1,
        "rules": [r for r in desired["rules"] if r["type"] != "deletion"],
    }
    assert Diff.diff_ruleset(desired, existing).changed
    assert not Diff.rule_matches(None, {"type": "deletion"})
    assert Diff.rule_matches({"type": "deletion"}, {"type": "deletion"})


# ------------------------------------------------------------------------ code coverage


def coverage_rule(ruleset: dict) -> dict:
    return next(rule for rule in ruleset["rules"] if rule["type"] == Diff.CODE_COVERAGE)


def test_no_code_coverage_rule_is_declared_until_a_repository_asks_for_one():
    """A coverage floor blocks every pull request that uploaded no coverage data, so an
    upgrade must never switch one on: absent keys send no rule at all."""
    assert not policy().declares_code_coverage
    assert all(rule["type"] != Diff.CODE_COVERAGE for rule in Diff.desired_rules(policy()))


def test_a_declared_minimum_renders_the_shape_the_rulesets_api_accepts():
    """An unset drop is left out, never sent as null.

    The forge *echoes* an unset threshold as null (the hand-made rulesets read back
    `"max_coverage_drop": null`), but its rule input types each threshold as a plain
    number (OpenAPI `repository-rule-code-coverage`). Sending the echo back is what made
    every reconcile fail: `Invalid property /rules/6: data matches no possible input`.
    """
    rules = Diff.desired_rules(policy(minimum_coverage=100))
    assert rules[-1] == {"type": "code_coverage", "parameters": {"minimum_coverage": 100}}
    assert json.dumps(rules[-1]) == (
        '{"type": "code_coverage", "parameters": {"minimum_coverage": 100}}'
    )


def test_a_declared_drop_alone_still_declares_the_rule():
    coverage = coverage_rule({"rules": Diff.desired_rules(policy(max_coverage_drop=2.5))})
    assert coverage["parameters"] == {"max_coverage_drop": 2.5}


def test_both_declared_thresholds_are_sent():
    coverage = coverage_rule(
        {"rules": Diff.desired_rules(policy(minimum_coverage=90, max_coverage_drop=0))}
    )
    # Zero is a real threshold ("may not drop at all"), not an unset one.
    assert coverage["parameters"] == {"minimum_coverage": 90, "max_coverage_drop": 0}


def test_no_rule_in_a_fully_declared_ruleset_sends_a_null_parameter():
    """The rulesets API takes no null inside a rule; one makes the whole PUT a 422."""
    full = policy(
        required_checks=("gates",),
        require_signed_commits=True,
        allowed_merge_methods=("squash",),
        merge_queue=MergeQueueConfig(enabled=True, merge_method="SQUASH"),
        minimum_coverage=100,
    )

    def nulls(value: object, path: str) -> list[str]:
        if value is None:
            return [path]
        if isinstance(value, dict):
            return [p for k, v in value.items() for p in nulls(v, f"{path}.{k}")]
        if isinstance(value, list):
            return [p for i, v in enumerate(value) for p in nulls(v, f"{path}[{i}]")]
        return []

    payload = Diff.build_ruleset("develop", full)
    assert [p for i, rule in enumerate(payload["rules"]) for p in nulls(rule, f"rules[{i}]")] == []


@pytest.mark.parametrize("field", ["minimum_coverage", "max_coverage_drop"])
@pytest.mark.parametrize("value", [True, "100", [100]])
def test_a_coverage_threshold_that_is_not_a_number_is_a_type_error(field, value):
    with pytest.raises(TypeError, match=f"rulesets.{field} must be a number from 0 to 100"):
        policy(**{field: value})


@pytest.mark.parametrize("field", ["minimum_coverage", "max_coverage_drop"])
@pytest.mark.parametrize("value", [-1, 100.5, float("nan"), float("inf")])
def test_a_coverage_threshold_outside_0_to_100_is_refused(field, value):
    with pytest.raises(ValueError, match=f"rulesets.{field} must be a number from 0 to 100"):
        policy(**{field: value})


def test_coverage_loads_per_branch_from_toml_and_stays_absent_where_undeclared(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        "[rulesets.integration]\nminimum_coverage = 100\n\n"
        "[rulesets.release]\nminimum_coverage = 90\nmax_coverage_drop = 0.5\n",
        encoding="utf-8",
    )
    loaded = InfrastructureGhConfig.load_config(tmp_path).rulesets
    assert loaded.integration.minimum_coverage == 100
    assert loaded.integration.max_coverage_drop is None
    assert (loaded.release.minimum_coverage, loaded.release.max_coverage_drop) == (90, 0.5)

    (tmp_path / ".vibey-gh.toml").write_text("[rulesets.integration]\n", encoding="utf-8")
    absent = InfrastructureGhConfig.load_config(tmp_path).rulesets
    assert not absent.integration.declares_code_coverage
    assert not absent.release.declares_code_coverage


def test_a_mistyped_coverage_key_in_toml_fails_the_load(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[rulesets.release]\nminimum_coverage = "100"\n', encoding="utf-8"
    )
    with pytest.raises(TypeError, match="rulesets.minimum_coverage"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_a_matching_live_coverage_rule_is_not_drift_and_a_differing_one_is():
    desired = Diff.build_ruleset("develop", policy(minimum_coverage=100))
    existing = json.loads(json.dumps({**desired, "id": 1}))
    assert not Diff.diff_ruleset(desired, existing).changed

    # The forge echoes the unset drop it was never sent as null; that is still "unset".
    coverage_rule(existing)["parameters"]["max_coverage_drop"] = None
    assert not Diff.diff_ruleset(desired, existing).changed

    coverage_rule(existing)["parameters"] = {"minimum_coverage": 80, "max_coverage_drop": None}
    assert Diff.diff_ruleset(desired, existing).changed


def test_a_live_drop_nobody_declared_is_drift():
    desired = Diff.build_ruleset("develop", policy(minimum_coverage=100))
    existing = json.loads(json.dumps({**desired, "id": 1}))
    coverage_rule(existing)["parameters"]["max_coverage_drop"] = 5
    assert Diff.diff_ruleset(desired, existing).changed


def test_a_declared_coverage_rule_missing_live_is_drift():
    desired = Diff.build_ruleset("develop", policy(minimum_coverage=100))
    existing = {
        **desired,
        "id": 1,
        "rules": [r for r in desired["rules"] if r["type"] != Diff.CODE_COVERAGE],
    }
    result = Diff.diff_ruleset(desired, existing)
    assert result.changed
    # The PUT that repairs it -- the one GitHub refused for every run after #1277 -- now
    # carries the floor and no null threshold.
    assert coverage_rule(result.payload) == {
        "type": "code_coverage",
        "parameters": {"minimum_coverage": 100},
    }


def test_ruleset_policy_honours_its_interface():
    assert isinstance(policy(minimum_coverage=100), RulesetConfigInterface)


# ------------------------------------------------------------------------- absent rules


def test_absent_rules_default_to_none_and_load_from_toml(tmp_path):
    assert policy().absent_rules == ()
    (tmp_path / ".vibey-gh.toml").write_text(
        '[rulesets.integration]\nabsent_rules = ["code_coverage", "creation"]\n',
        encoding="utf-8",
    )
    loaded = InfrastructureGhConfig.load_config(tmp_path).rulesets
    assert loaded.integration.absent_rules == ("code_coverage", "creation")
    assert loaded.release.absent_rules == ()


def test_absent_rules_given_as_a_bare_string_is_a_type_error(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[rulesets.integration]\nabsent_rules = "code_coverage"\n', encoding="utf-8"
    )
    with pytest.raises(TypeError, match="rulesets.absent_rules must be a list"):
        InfrastructureGhConfig.load_config(tmp_path)


@pytest.mark.parametrize("value", [1, None, ["x"]])
def test_an_absent_rules_entry_that_is_not_a_string_is_a_type_error(value):
    with pytest.raises(TypeError, match="rulesets.absent_rules entries must be strings"):
        policy(absent_rules=(value,))


def test_absent_rules_must_be_unique_and_nonempty():
    with pytest.raises(ValueError, match="rulesets.absent_rules entries must be unique"):
        policy(absent_rules=("creation", "creation"))
    with pytest.raises(ValueError, match="rulesets.absent_rules entries must be non-empty"):
        policy(absent_rules=(" ",))


@pytest.mark.parametrize(
    ("kind", "changes"),
    [
        ("deletion", {}),
        ("non_fast_forward", {}),
        ("pull_request", {}),
        ("required_linear_history", {}),
        ("required_status_checks", {}),
        ("code_coverage", {"minimum_coverage": 100}),
        ("code_coverage", {"max_coverage_drop": 0}),
        ("required_signatures", {"require_signed_commits": True}),
        ("merge_queue", {"merge_queue": MergeQueueConfig(enabled=True)}),
    ],
)
def test_a_rule_type_cannot_be_both_declared_and_absent(kind, changes):
    with pytest.raises(ValueError, match=f"rulesets.absent_rules names {kind}, which"):
        policy(absent_rules=(kind,), **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"require_linear_history": False, "required_checks": ()},
        {
            "require_signed_commits": True,
            "minimum_coverage": 100,
            "merge_queue": MergeQueueConfig(enabled=True),
        },
    ],
)
def test_declared_rule_types_are_exactly_the_types_desired_rules_renders(changes):
    """`RulesetConfig` cannot import `rulesets`, so it mirrors the rule types by hand; this
    is what stops the two lists drifting apart."""
    value = policy(**changes)
    assert value.declared_rule_types == {rule["type"] for rule in Diff.desired_rules(value)}


def test_a_live_absent_rule_is_dropped_from_the_payload_and_reported():
    desired = Diff.build_ruleset("develop", policy(absent_rules=("code_coverage",)))
    existing = {
        **desired,
        "id": 1,
        "rules": [
            *desired["rules"],
            {"type": "code_coverage", "parameters": {"minimum_coverage": 100}},
        ],
    }
    result = Diff.diff_ruleset(desired, existing, absent=("code_coverage",))
    assert result.changed
    assert result.removed_rules == ("code_coverage",)
    assert result.unexpected_rules == ()
    assert all(rule["type"] != "code_coverage" for rule in result.payload["rules"])
    assert result.payload["rules"] == desired["rules"]


def test_an_absent_rule_that_is_not_live_is_no_drift():
    desired = Diff.build_ruleset("develop", policy(absent_rules=("code_coverage",)))
    result = Diff.diff_ruleset(desired, {**desired, "id": 1}, absent=("code_coverage",))
    assert not result.changed
    assert result.removed_rules == ()


def test_an_absent_rule_does_not_stop_another_unexpected_rule_being_preserved():
    desired = Diff.build_ruleset("develop", policy())
    existing = {
        **desired,
        "id": 1,
        "rules": [*desired["rules"], {"type": "code_coverage"}, {"type": "creation"}],
    }
    result = Diff.diff_ruleset(desired, existing, absent=("code_coverage",))
    assert result.removed_rules == ("code_coverage",)
    assert result.unexpected_rules == ("creation",)
    assert {"type": "creation"} in result.payload["rules"]


def test_a_ruleset_that_does_not_exist_yet_has_nothing_to_remove():
    desired = Diff.build_ruleset("develop", policy(absent_rules=("code_coverage",)))
    result = Diff.diff_ruleset(desired, None, absent=("code_coverage",))
    assert result.changed and result.removed_rules == ()


def test_reconcile_one_puts_a_payload_without_the_absent_rule(monkeypatch):
    desired = Diff.build_ruleset("develop", policy(absent_rules=("code_coverage",)))
    live = {
        **desired,
        "id": 9,
        "rules": [*desired["rules"], {"type": "code_coverage", "parameters": {}}],
    }
    monkeypatch.setattr(Diff, "fetch_ruleset", lambda name: live)
    updated = []
    monkeypatch.setattr(Diff, "update_ruleset", lambda rid, payload: updated.append((rid, payload)))
    outcome = Diff.reconcile_one("develop", policy(absent_rules=("code_coverage",)))
    assert outcome["changed"] and outcome["applied"]
    assert outcome["removed_rules"] == ["code_coverage"]
    assert updated[0][0] == 9
    assert all(rule["type"] != "code_coverage" for rule in updated[0][1]["rules"])

    updated.clear()
    dry = Diff.reconcile_one("develop", policy(absent_rules=("code_coverage",)), dry_run=True)
    assert dry["changed"] and not dry["applied"] and updated == []


def test_ruleset_policy_honours_its_interface_for_absent_rules():
    assert policy(absent_rules=("creation",)).absent_rules == ("creation",)
