# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reconcile GitHub repository rulesets from `.vibey-gh.toml`.

`repository-profile.yml` reconciles description, topics, and collaboration settings, then
only *verifies* that the integration and release branches are protected — nothing ever set
that protection. This module is what sets it, using the same idempotent read-compare-write
shape that verification already trusts.

Building a desired ruleset and comparing it against a fetched one is pure and dependency
free, so that logic lives here with no I/O; the functions that talk to `gh` sit beside it,
exactly the split `vibey.infrastructure.gh.services.reconcile` already uses for branch reconciliation. A rule type
the configuration does not mention is never removed from an existing ruleset — it is
carried forward untouched and reported as unexpected, because a silent deletion of someone
else's rule is indistinguishable from data loss.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any, cast

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.github_state import GithubState
from vibey.infrastructure.gh.services.interfaces.diff_interface import DiffInterface
from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig


@dataclass(frozen=True)
class Diff(DiffInterface):
    """The result of comparing a desired ruleset against what GitHub actually has."""

    DELETION = "deletion"

    NON_FAST_FORWARD = "non_fast_forward"

    LINEAR_HISTORY = "required_linear_history"

    SIGNATURES = "required_signatures"

    PULL_REQUEST = "pull_request"

    STATUS_CHECKS = "required_status_checks"

    MERGE_QUEUE = "merge_queue"

    CODE_COVERAGE = "code_coverage"

    COVERAGE_THRESHOLDS = ("minimum_coverage", "max_coverage_drop")

    @staticmethod
    def ruleset_name(branch: str) -> str:
        """The name this automation looks for and creates. Stable across a branch rename in
        `[branches]`, because it is derived from the resolved branch, not the config key."""
        return f"vibey-gh: {branch}"

    @staticmethod
    def desired_rules(policy: RulesetConfig) -> list[dict[str, Any]]:
        """The rule list one ruleset should declare, built from policy alone.

        `deletion` and `non_fast_forward` are unconditional: `RulesetConfig` already refuses to
        construct with `allow_deletions` or `allow_force_pushes` true, so every desired ruleset
        blocks both by construction rather than by a runtime branch here.
        """
        rules: list[dict[str, Any]] = [{"type": Diff.DELETION}, {"type": Diff.NON_FAST_FORWARD}]
        if policy.require_linear_history:
            rules.append({"type": Diff.LINEAR_HISTORY})
        if policy.require_signed_commits:
            rules.append({"type": Diff.SIGNATURES})
        pull_request: dict[str, Any] = {
            "required_approving_review_count": policy.required_approvals,
            "dismiss_stale_reviews_on_push": policy.dismiss_stale_reviews,
            "require_code_owner_review": policy.require_code_owner_review,
            "require_last_push_approval": False,
            "required_review_thread_resolution": policy.require_conversation_resolution,
        }
        if policy.allowed_merge_methods:
            # Only when declared: absent, the forge allows every method the repository does,
            # and an upgrade that narrowed that would decide an adopter's merges for them.
            pull_request["allowed_merge_methods"] = list(policy.allowed_merge_methods)
        rules.append({"type": Diff.PULL_REQUEST, "parameters": pull_request})
        if policy.required_checks:
            rules.append(
                {
                    "type": Diff.STATUS_CHECKS,
                    "parameters": {
                        "required_status_checks": [
                            {"context": check} for check in policy.required_checks
                        ],
                        "strict_required_status_checks_policy": policy.strict_required_checks,
                    },
                }
            )
        if policy.merge_queue.enabled:
            # Emitted only when declared. A queue is the one rule here that changes when a
            # merge happens rather than whether it may, so an adopter opts in (ADR-0036).
            queue = policy.merge_queue
            rules.append(
                {
                    "type": Diff.MERGE_QUEUE,
                    "parameters": {
                        "check_response_timeout_minutes": queue.check_response_timeout_minutes,
                        "grouping_strategy": queue.grouping_strategy,
                        "max_entries_to_build": queue.max_entries_to_build,
                        "max_entries_to_merge": queue.max_entries_to_merge,
                        "merge_method": queue.merge_method,
                        "min_entries_to_merge": queue.min_entries_to_merge,
                        "min_entries_to_merge_wait_minutes": queue.min_entries_to_merge_wait_minutes,
                    },
                }
            )
        if policy.declares_code_coverage:
            # Emitted only when declared: a coverage floor blocks every pull request that has
            # not uploaded coverage data, so an upgrade must never switch one on. Only declared
            # thresholds are sent (see COVERAGE_THRESHOLDS: the forge refuses a null one), and
            # `rule_matches` still reads a live threshold nobody declared as drift.
            declared = {
                "minimum_coverage": policy.minimum_coverage,
                "max_coverage_drop": policy.max_coverage_drop,
            }
            rules.append(
                {
                    "type": Diff.CODE_COVERAGE,
                    "parameters": {
                        key: value for key, value in declared.items() if value is not None
                    },
                }
            )
        return rules

    @staticmethod
    def bypass_actor_payload(bypass_actors: tuple[str, ...]) -> list[dict[str, Any]]:
        """`"RepositoryRole:5"` becomes the actor object the rulesets API expects.

        `RulesetConfig` already validates the `<type>:<id>` shape, so this only ever splits
        already-trusted strings.
        """
        payload = []
        for actor in bypass_actors:
            actor_type, sep, actor_id = actor.partition(":")
            payload.append(
                {
                    # `OrganizationAdmin` and `DeployKey` are identified by type alone; the API
                    # returns `actor_id: null` for them and rejects an id.
                    "actor_id": int(actor_id) if sep else None,
                    "actor_type": actor_type,
                    "bypass_mode": "always",
                }
            )
        return payload

    @staticmethod
    def build_ruleset(branch: str, policy: RulesetConfig) -> dict[str, Any]:
        """The complete desired ruleset payload for one branch, ready to `POST` or `PUT`."""
        return {
            "name": Diff.ruleset_name(branch),
            "target": "branch",
            "enforcement": "active",
            "bypass_actors": Diff.bypass_actor_payload(policy.bypass_actors),
            "conditions": {"ref_name": {"include": [f"refs/heads/{branch}"], "exclude": []}},
            "rules": Diff.desired_rules(policy),
        }

    @staticmethod
    def _rules_by_type(rules: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        return {rule["type"]: rule for rule in rules}

    @staticmethod
    def _bypass_key(actors: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
        """Return a deterministic comparison key for the API's mixed actor shapes.

        GitHub uses ``null`` for type-only actors and integers for numeric actors.  Stringifying
        each field keeps sorting total when both forms occur in one response.
        """
        return sorted(
            (
                str(actor.get("actor_id")),
                str(actor.get("actor_type")),
                str(actor.get("bypass_mode")),
            )
            for actor in actors
        )

    @staticmethod
    def rule_matches(existing: dict[str, Any] | None, desired: dict[str, Any]) -> bool:
        """Whether a fetched rule already says everything `desired` declares.

        Only the DECLARED parameters are compared. The forge answers with parameters nobody
        sent -- defaults it added after this module was written -- and comparing whole
        dictionaries reports those as drift on every run, which makes a drift check that is
        always red and therefore never read. Status checks compare by context alone, in any
        order: the forge may echo an integration id the declaration never pinned. A coverage
        threshold left undeclared is the one exception: it is omitted from the payload, so it
        must be unset live too -- a drop somebody added by hand is drift, not a match.
        """
        if existing is None:
            return False
        have = existing.get("parameters") or {}
        if desired.get("type") == Diff.CODE_COVERAGE:
            wanted = desired.get("parameters") or {}
            if any(
                have.get(key) is not None for key in Diff.COVERAGE_THRESHOLDS if key not in wanted
            ):
                return False
        for key, value in (desired.get("parameters") or {}).items():
            if key == "required_status_checks":
                live = sorted(str(check.get("context")) for check in have.get(key) or [])
                if live != sorted(str(check["context"]) for check in value):
                    return False
            elif key == "allowed_merge_methods":
                if sorted(have.get(key) or []) != sorted(value):
                    return False
            elif have.get(key) != value:
                return False
        return True

    changed: bool
    payload: dict[str, Any]
    unexpected_rules: tuple[str, ...]
    # Live rules the declaration names in `absent_rules`: left out of `payload`, so the PUT
    # removes them. Empty when nothing declared absent is live.
    removed_rules: tuple[str, ...] = ()

    @staticmethod
    def diff_ruleset(
        desired: dict[str, Any],
        existing: dict[str, Any] | None,
        absent: tuple[str, ...] = (),
    ) -> Diff:
        """Compare `desired` against a fetched ruleset without ever discarding an unmentioned
        rule: `payload` always carries every rule `existing` had that `desired` did not -- except
        one whose type is in `absent`, which the declaration says must not exist."""
        if existing is None:
            return Diff(True, desired, ())

        desired_by_type = Diff._rules_by_type(desired["rules"])
        existing_by_type = Diff._rules_by_type(existing.get("rules", []))
        removed = tuple(sorted(set(existing_by_type) & set(absent)))
        unexpected = tuple(sorted(set(existing_by_type) - set(desired_by_type) - set(removed)))
        merged_rules = [existing_by_type[kind] for kind in unexpected] + desired["rules"]

        changed = (
            bool(removed)
            or existing.get("target") != desired["target"]
            or existing.get("enforcement") != desired["enforcement"]
            or Diff._bypass_key(existing.get("bypass_actors") or [])
            != Diff._bypass_key(desired["bypass_actors"])
            or existing.get("conditions") != desired["conditions"]
            or any(
                not Diff.rule_matches(existing_by_type.get(kind), rule)
                for kind, rule in desired_by_type.items()
            )
        )
        payload = {**desired, "rules": merged_rules}
        return Diff(changed, payload, unexpected, removed)

    @staticmethod
    def _api(*args: str, input_json: dict[str, Any] | None = None) -> Any:
        command = ["gh", "api", *args]
        if input_json is not None:
            # `gh api` ignores stdin unless it is told to read it. Without this the body is
            # silently empty and GitHub answers "data cannot be null" — which is how every
            # ruleset reconciliation failed with a 422 while the payload was perfectly good.
            command += ["--input", "-"]
        run = subprocess.run(
            command,
            input=json.dumps(input_json) if input_json is not None else None,
            capture_output=True,
            text=True,
            check=False,
        )
        if run.returncode:
            raise RuntimeError(f"gh api {' '.join(args)}: {run.stderr.strip()}")
        return json.loads(run.stdout) if run.stdout.strip() else None

    @staticmethod
    def fetch_ruleset(name: str) -> dict[str, Any] | None:
        """The named ruleset, fully populated with its rules — or `None` if none exists yet.

        The list endpoint's entries omit `rules`, so a match is re-fetched by ID rather than
        compared against the summary GitHub hands back from the list.
        """
        repository = GithubState.repository()
        listing = Diff._api(f"repos/{repository}/rulesets") or []
        for item in listing:
            if item.get("name") == name:
                return cast(
                    "dict[str, Any] | None", Diff._api(f"repos/{repository}/rulesets/{item['id']}")
                )
        return None

    @staticmethod
    def create_ruleset(payload: dict[str, Any]) -> None:
        Diff._api(
            f"repos/{GithubState.repository()}/rulesets", "--method", "POST", input_json=payload
        )

    @staticmethod
    def update_ruleset(ruleset_id: int, payload: dict[str, Any]) -> None:
        Diff._api(
            f"repos/{GithubState.repository()}/rulesets/{ruleset_id}",
            "--method",
            "PUT",
            input_json=payload,
        )

    @staticmethod
    def reconcile_one(
        branch: str, policy: RulesetConfig, *, dry_run: bool = False
    ) -> dict[str, Any]:
        """Decide and, unless `dry_run`, apply the outcome for one branch's ruleset.

        A ruleset the API refuses raises rather than being swallowed: a skipped reconciliation
        is indistinguishable from a satisfied one, and that is exactly the silent-skip failure
        mode this module must not repeat.
        """
        name = Diff.ruleset_name(branch)
        desired = Diff.build_ruleset(branch, policy)
        existing = Diff.fetch_ruleset(name)
        result = Diff.diff_ruleset(desired, existing, policy.absent_rules)
        outcome: dict[str, Any] = {
            "ruleset": name,
            "branch": branch,
            "changed": result.changed,
            "unexpected_rules": list(result.unexpected_rules),
            "removed_rules": list(result.removed_rules),
            "applied": False,
        }
        if dry_run or not result.changed:
            return outcome
        if existing is None:
            Diff.create_ruleset(result.payload)
        else:
            Diff.update_ruleset(existing["id"], result.payload)
        outcome["applied"] = True
        return outcome

    @staticmethod
    def reconcile(cfg: GhConfig, *, dry_run: bool = False) -> list[dict[str, Any]]:
        """Reconcile every configured ruleset. Empty when `[rulesets].enabled` is false."""
        if not cfg.rulesets.enabled:
            return []
        targets = (
            (cfg.integration_branch, cfg.rulesets.integration),
            (cfg.release_branch, cfg.rulesets.release),
        )
        return [Diff.reconcile_one(branch, policy, dry_run=dry_run) for branch, policy in targets]
