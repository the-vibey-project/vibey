# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The mapping between a ruleset document and Forgejo's `branch_protections`.

Pure: no I/O and no state. Forgejo covers part of what a ruleset can say, so every item it
cannot express is named and the whole document refused; a rule is never silently dropped.
The field names follow Forgejo's API documentation and are unverified against a live server.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.forgejo_rules_profile import ForgejoRulesProfile
from vibey.infrastructure.gh.services.interfaces.forgejo_branch_rules_interface import (
    ForgejoBranchRulesInterface,
)
from vibey.infrastructure.gh.services.not_supported import NotSupported


@dataclass(frozen=True)
class ForgejoBranchRules(ForgejoBranchRulesInterface):
    """Compared by its profile, so two adapters declaring the same rules are equal."""

    #: The default declares nothing, so every rule Forgejo lacks is refused.
    profile: ForgejoRulesProfile = field(default_factory=ForgejoRulesProfile)

    RULE_TYPES = (
        "deletion",
        "non_fast_forward",
        "required_signatures",
        "pull_request",
        "required_status_checks",
    )

    REFUSED_PARAMETERS = (
        "require_code_owner_review",
        "require_last_push_approval",
        "required_review_thread_resolution",
        "allowed_merge_methods",
    )

    #: The nearest Forgejo setting for each rule a profile may map.
    MAPPED_SETTINGS = (
        ("require_last_push_approval", "dismiss_stale_approvals"),
        ("require_code_owner_review", "block_on_official_review_requests"),
    )

    def protection(self, document: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        items: list[str] = []
        target = document.get("target")
        if target != "branch":
            items.append(f"target {target!r}")
        enforcement = document.get("enforcement")
        if enforcement != "active":
            items.append(f"enforcement {enforcement!r}")
        if document.get("bypass_actors"):
            items.append("bypass_actors")
        if not self.branch(document):
            items.append("conditions")
        rules: dict[str, dict[str, Any]] = {}
        for rule in document.get("rules") or []:
            kind = str(rule.get("type"))
            rules[kind] = rule.get("parameters") or {}
            if kind not in ForgejoBranchRules.RULE_TYPES:
                items.append(kind)
        pull = rules.get("pull_request", {})
        items += [name for name in ForgejoBranchRules.REFUSED_PARAMETERS if pull.get(name)]
        declared = {*self.profile.map, *dict(self.profile.waive)}
        items = [item for item in items if item not in declared]
        if items:
            reason = f"no equivalent for {', '.join(items)}"
            return None, NotSupported(ForgeKind.FORGEJO, "branch rules", reason).problem
        checks = rules.get("required_status_checks", {})
        contexts = [check["context"] for check in checks.get("required_status_checks") or []]
        payload = {
            "enable_push": False,
            "require_signed_commits": "required_signatures" in rules,
            "required_approvals": pull.get("required_approving_review_count", 0),
            "dismiss_stale_approvals": pull.get("dismiss_stale_reviews_on_push", False),
            "enable_status_check": bool(contexts),
            "status_check_contexts": contexts,
            "block_on_outdated_branch": checks.get("strict_required_status_checks_policy", False),
        }
        for rule, setting in ForgejoBranchRules.MAPPED_SETTINGS:
            if rule in self.profile.map and pull.get(rule):
                payload[setting] = True
        return payload, ""

    def waivers(self, document: dict[str, Any]) -> tuple[str, ...]:
        """One line for each waived rule `document` holds, so no rule is dropped silently."""
        present: set[str] = set()
        if document.get("bypass_actors"):
            present.add("bypass_actors")
        for rule in document.get("rules") or []:
            present.add(str(rule.get("type")))
            if rule.get("type") == "pull_request":
                parameters = rule.get("parameters") or {}
                present.update(name for name, value in parameters.items() if value)
        reasons = dict(self.profile.waive)
        return tuple(
            f"WAIVED on Forgejo: {name} — {reasons[name]}"
            for name in ForgejoRulesProfile.REFUSED_RULES
            if name in reasons and name in present
        )

    def branch(self, document: dict[str, Any]) -> str:
        conditions = document.get("conditions") or {}
        include = (conditions.get("ref_name") or {}).get("include") or []
        branch = str(include[0]).removeprefix("refs/heads/") if len(include) == 1 else ""
        expected = {"ref_name": {"include": [f"refs/heads/{branch}"], "exclude": []}}
        return branch if conditions == expected else ""

    def document(self, protection: dict[str, Any], name: str, branch: str) -> dict[str, Any]:
        rules: list[dict[str, Any]] = [{"type": "deletion"}, {"type": "non_fast_forward"}]
        if protection.get("require_signed_commits"):
            rules.append({"type": "required_signatures"})
        pull = {
            "required_approving_review_count": int(protection.get("required_approvals") or 0),
            "dismiss_stale_reviews_on_push": bool(protection.get("dismiss_stale_approvals")),
            "require_code_owner_review": False,
            "require_last_push_approval": False,
            "required_review_thread_resolution": False,
        }
        rules.append({"type": "pull_request", "parameters": pull})
        contexts = protection.get("status_check_contexts") or []
        if protection.get("enable_status_check") and contexts:
            checks = {
                "required_status_checks": [{"context": context} for context in contexts],
                "strict_required_status_checks_policy": bool(
                    protection.get("block_on_outdated_branch")
                ),
            }
            rules.append({"type": "required_status_checks", "parameters": checks})
        return {
            "id": branch,
            "name": name,
            "target": "branch",
            "enforcement": "active",
            "bypass_actors": [],
            "conditions": {"ref_name": {"include": [f"refs/heads/{branch}"], "exclude": []}},
            "rules": rules,
        }
