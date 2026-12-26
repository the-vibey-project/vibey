# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.forgejo_rules_profile import ForgejoRulesProfile
from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig


@dataclass(frozen=True)
class RulesetsConfig:
    """Whether and how declared repository rulesets are reconciled.

    Branch names are not configured here — `[rulesets.integration]` always targets
    `branches.integration` and `[rulesets.release]` always targets `branches.release`, so a
    repository that renamed either branch does not have to repeat the name.
    """

    enabled: bool = True
    integration: RulesetConfig = RulesetConfig(
        required_checks=InfrastructureGhConfig.DEFAULT_INTEGRATION_RULESET_CHECKS,
        required_approvals=0,
    )
    release: RulesetConfig = RulesetConfig(
        required_checks=InfrastructureGhConfig.DEFAULT_RELEASE_RULESET_CHECKS,
        required_approvals=1,
        # The release branch is promoted by a rebase, not a squash, so its queue must be
        # told so here too -- inert while the queue is off, wrong the moment it is on.
        merge_queue=MergeQueueConfig(merge_method="REBASE"),
    )
    # Applied by `ForgejoBranchRules` when the Forgejo adapter writes branch rules.
    forgejo: ForgejoRulesProfile = ForgejoRulesProfile()
    # Applying this to Forgejo is #538's; today it is declared and read, nothing more.
    forgejo: ForgejoRulesProfile = ForgejoRulesProfile()
