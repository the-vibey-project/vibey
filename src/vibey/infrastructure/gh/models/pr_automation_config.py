# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.pr_af_config import PrAfConfig
from vibey.infrastructure.gh.models.pr_automation_fallback_config import PrAutomationFallbackConfig
from vibey.infrastructure.gh.models.pr_automation_observability_config import (
    PrAutomationObservabilityConfig,
)
from vibey.infrastructure.gh.models.pr_automation_sovereign_repair_config import (
    PrAutomationSovereignRepairConfig,
)
from vibey.infrastructure.gh.models.review_canary_config import ReviewCanaryConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


@dataclass(frozen=True)
class PrAutomationConfig:
    enabled: bool = True
    scan_workflows: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_SCAN_WORKFLOWS
    ignored_checks: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_IGNORED_CHECKS
    max_repair_attempts: int = 3
    model: str = "claude-sonnet-5"
    # The most turns the paid exact-head review may take. A review that passes it is thrown
    # away however well it ended, so a large pull request needs room.
    review_max_turns: int = 100
    review_untrusted_authors: bool = True
    repair_untrusted_authors: bool = True
    replace_fork_prs: bool = True
    retain_schedule_backstop: bool = True
    # Claude Code plugin marketplaces and plugins the review, repair, and conflict jobs
    # load. Empty by default: the marketplace these templates once hard-coded
    # (github.com/the-vibey-project/vibey-skills) no longer exists, and a marketplace
    # that cannot be cloned fails the review outright rather than reviewing without it.
    # An entry is an https Git URL, or a path relative to the repository root, which is
    # read from the trusted checkout of the default branch -- never from the pull
    # request's own tree, so a contributor cannot choose the plugins that review them.
    plugin_marketplaces: tuple[str, ...] = ()
    plugins: tuple[str, ...] = ()
    # Whether `conventional-commits.yml` REWRITES a nonconforming subject, or only
    # reports it. True by default because that is what the workflow has always done and
    # ADR-0018 forbids quietly taking a working capability away from an adopter.
    #
    # The trade a repository is choosing here is real: normalisation produces
    # `chore: <the original subject>`, which conforms without choosing a meaningful type,
    # so a bug fix normalised this way is filed as a chore -- and in a repository whose
    # changelog sections are derived from the type, that is a wrong label rather than a
    # missing one. Set it false where the author should pick the type themselves; the
    # check still runs and still fails, just without rewriting anybody's history.
    normalise_commit_subjects: bool = True
    # The declaration sub-doctrine 8.b asks for before a paid counterparty is reached: may
    # the exact-head review call the paid model (`anthropics/claude-code-action`, holding
    # `[ai] auth_secret`)? FALSE by default, because 8.b makes paid declared-only --
    # undeclared means sovereign only. False, the sovereign lane answers the WHOLE review
    # (both halves of `vibey.infrastructure.gh.review_contract`) for a trusted author whose head is in
    # this repository, the paid `review` job never runs, and every other pull request --
    # an outside author, a fork, or one arriving while the sovereign runner is down -- is
    # told plainly that it needs a human review. True keeps the two-lane review exactly as
    # it was: the sovereign lane carries the diff half for a trusted author and the paid
    # reviewer the rest, or the whole review for anyone else.
    #
    # One key per paid use, like `review_untrusted_authors` / `repair_untrusted_authors`
    # beside it: whether the review may be paid is a different question from whether an
    # agent may edit the branch, and a repository may well answer them differently.
    paid_review: bool = False
    # With a paid review declared, ask it FIRST: when the credential `[ai] auth_secret` names
    # is defined, the local lane is not offered and the paid reviewer answers the whole
    # review. FALSE by default, because sub-doctrine 8.a puts the sovereign lane first and
    # leaving that order is the repository's own declaration. It also means no local verdict
    # stands in reserve when the paid call gives none.
    paid_review_first: bool = False
    # May the repair job hand failing scans (or the paid review's findings) to the paid
    # model to edit the branch? False by default (8.b). Undeclared, the job is never
    # scheduled and the gate says a human is needed for the failing scans.
    paid_repair: bool = False
    # May the conflict-resolution job hand a merge conflict to the paid model? False by
    # default (8.b). Undeclared, the job is never scheduled and the run says a human is
    # needed to resolve the conflict.
    paid_conflict_resolution: bool = False
    observability: PrAutomationObservabilityConfig = PrAutomationObservabilityConfig()
    fallback: PrAutomationFallbackConfig = PrAutomationFallbackConfig()
    sovereign_repair: PrAutomationSovereignRepairConfig = PrAutomationSovereignRepairConfig()
    review_canary: ReviewCanaryConfig = ReviewCanaryConfig()
    pr_af: PrAfConfig = PrAfConfig()

    def __post_init__(self) -> None:
        turns = self.review_max_turns
        if not isinstance(turns, int) or isinstance(turns, bool) or turns < 1:
            raise ValueError(
                f"pr_automation.review_max_turns must be a whole number above zero, not {turns!r}"
            )
        for key in (
            "paid_review",
            "paid_review_first",
            "paid_repair",
            "paid_conflict_resolution",
        ):
            value = getattr(self, key)
            if not isinstance(value, bool):
                # A declaration is a human writing `true`. A string or a number read as
                # truthy would reach for a paid counterparty on a typo. ValueError, like
                # every other refusal of a configuration value here: callers handle one.
                raise ValueError(  # noqa: TRY004
                    f"pr_automation.{key} must be true or false, not {value!r}"
                )
        InfrastructureGhConfig._unique_nonempty("pr_automation.scan_workflows", self.scan_workflows)
        InfrastructureGhConfig._unique_nonempty("pr_automation.ignored_checks", self.ignored_checks)
        InfrastructureGhConfig._unique_nonempty(
            "pr_automation.plugin_marketplaces", self.plugin_marketplaces
        )
        InfrastructureGhConfig._unique_nonempty("pr_automation.plugins", self.plugins)
        for entry in self.plugin_marketplaces:
            if entry.startswith("https://"):
                if any(char.isspace() for char in entry):
                    raise ValueError(
                        f"pr_automation.plugin_marketplaces URL contains whitespace: {entry!r}"
                    )
            elif (
                entry.startswith(("/", "~"))
                or "://" in entry
                or ".." in Path(entry).parts
                or any(char.isspace() for char in entry)
            ):
                raise ValueError(
                    "pr_automation.plugin_marketplaces entries must be an https Git URL or a"
                    f" repository-relative path without '..': {entry!r}"
                )
        for plugin in self.plugins:
            name, at, marketplace = plugin.partition("@")
            if not (name and at and marketplace) or any(char.isspace() for char in plugin):
                raise ValueError(
                    f"pr_automation.plugins entries must be '<plugin>@<marketplace>': {plugin!r}"
                )
        if self.plugins and not self.plugin_marketplaces:
            raise ValueError("pr_automation.plugins needs at least one plugin_marketplaces entry")
        if self.enabled and not self.scan_workflows:
            raise ValueError("pr_automation.scan_workflows must not be empty when enabled")
        if not 1 <= self.max_repair_attempts <= 10:
            raise ValueError("pr_automation.max_repair_attempts must be between 1 and 10")
        if not self.model.strip():
            raise ValueError("pr_automation.model must not be empty")
