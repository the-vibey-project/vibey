# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass

from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.ruleset_config_interface import (
    RulesetConfigInterface,
)


@dataclass(frozen=True)
class RulesetConfig(RulesetConfigInterface):
    """Declared branch-protection policy for one permanent branch.

    `allow_force_pushes` and `allow_deletions` are rejected outright rather than merely
    defaulted, because this config shape only ever targets a permanent branch: the
    non-deletion, non-rewrite guarantee this project claims cannot become one keystroke
    away from silently disabled.
    """

    required_checks: tuple[str, ...] = ()
    strict_required_checks: bool = True
    required_approvals: int = 0
    dismiss_stale_reviews: bool = True
    # A review from the owner CODEOWNERS names, on a pull request touching an owned path.
    # False by default because it is inert without a CODEOWNERS file and, with one, blocks
    # every pull request touching an owned path until that owner approves -- a decision
    # about who may merge what, which an upgrade must never make for an adopter.
    require_code_owner_review: bool = False
    require_conversation_resolution: bool = True
    require_linear_history: bool = True
    require_signed_commits: bool = False
    allow_force_pushes: bool = False
    allow_deletions: bool = False
    bypass_actors: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_RULESET_BYPASS_ACTORS
    merge_queue: MergeQueueConfig = MergeQueueConfig()
    # The merge methods a pull request into this branch may use, per branch. Empty is
    # "not declared": the rule carries no restriction and the forge's own default (every
    # method the repository allows) stands, so upgrading never narrows anybody's merges.
    # A release branch promoted by rebase declares ("rebase",): the one hand-run squash of
    # a promotion concatenated 221 commit messages into one body, a quoted skip-ci marker
    # among them, and GitHub then ran no push workflow on the release branch at all.
    allowed_merge_methods: tuple[str, ...] = ()
    # GitHub's `code_coverage` rule: the line-coverage percentage a pull request must reach
    # (`minimum_coverage`) and the most it may drop against the default branch
    # (`max_coverage_drop`), both 0-100. Absent is "not declared" and sends no rule, so an
    # upgrade never starts blocking anybody's merges on coverage data they never uploaded.
    # Declaring either one declares the rule; the other is then left out of the payload.
    # The forge echoes an unset threshold as null but refuses a null one on input (422).
    minimum_coverage: int | float | None = None
    max_coverage_drop: int | float | None = None
    # Rule types that must NOT exist on this branch's ruleset. The reconciler otherwise
    # carries forward every live rule the declaration does not name (a silent deletion of
    # someone's rule is the worse failure), so removing one needs a declaration of its own:
    # a type listed here is dropped from the payload and reported, and `rulesets --check`
    # fails while it is live. Empty is "none declared absent". A type that this policy also
    # declares is refused at load: the two statements cannot both hold.
    absent_rules: tuple[str, ...] = ()

    @staticmethod
    def _coverage_percent(name: str, value: object) -> None:
        """Refuse a coverage threshold the forge would reject, naming the key.

        A method, not a module function, because only this class reads these two keys.
        `bool` is refused first: it is an `int` to Python, and `true` read as 1% would be
        a floor nobody meant.
        """
        if value is None:
            return
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise TypeError(f"rulesets.{name} must be a number from 0 to 100, got {value!r}")
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"rulesets.{name} must be a number from 0 to 100, got {value!r}")

    @property
    def declares_code_coverage(self) -> bool:
        """Whether this branch declares GitHub's `code_coverage` rule at all."""
        return self.minimum_coverage is not None or self.max_coverage_drop is not None

    @property
    def declared_rule_types(self) -> set[str]:
        """The rule types `vibey.infrastructure.gh.services.diff.Diff.desired_rules` renders for this policy.

        Mirrored here, not imported, because `rulesets` imports this module; a test holds
        the two lists equal. `absent_rules` is validated against it at construction.
        """
        kinds = {"deletion", "non_fast_forward", "pull_request"}
        for kind, declared in (
            ("required_linear_history", self.require_linear_history),
            ("required_signatures", self.require_signed_commits),
            ("required_status_checks", bool(self.required_checks)),
            ("merge_queue", self.merge_queue.enabled),
            ("code_coverage", self.declares_code_coverage),
        ):
            if declared:
                kinds.add(kind)
        return kinds

    def __post_init__(self) -> None:
        if any(not isinstance(kind, str) for kind in self.absent_rules):
            raise TypeError(
                f"rulesets.absent_rules entries must be strings, got {self.absent_rules!r}"
            )
        InfrastructureGhConfig._unique_nonempty("rulesets.absent_rules", self.absent_rules)
        for kind in self.absent_rules:
            if kind in self.declared_rule_types:
                raise ValueError(
                    f"rulesets.absent_rules names {kind}, which this ruleset also declares; "
                    "remove one of the two"
                )
        self._coverage_percent("minimum_coverage", self.minimum_coverage)
        self._coverage_percent("max_coverage_drop", self.max_coverage_drop)
        InfrastructureGhConfig._unique_nonempty(
            "rulesets.allowed_merge_methods", self.allowed_merge_methods
        )
        unknown = sorted(
            set(self.allowed_merge_methods) - set(InfrastructureGhConfig.RULESET_MERGE_METHODS)
        )
        if unknown:
            raise ValueError(
                "rulesets.allowed_merge_methods entries must be among "
                f"{', '.join(InfrastructureGhConfig.RULESET_MERGE_METHODS)}; got {', '.join(unknown)}"
            )
        if (
            self.allowed_merge_methods
            and self.merge_queue.enabled
            and self.merge_queue.merge_method.lower() not in self.allowed_merge_methods
        ):
            # A queue that merges by a method the branch refuses can never land anything.
            raise ValueError(
                f"rulesets.merge_queue.merge_method {self.merge_queue.merge_method} is not "
                "among rulesets.allowed_merge_methods"
            )
        if (
            self.merge_queue.enabled
            and self.require_linear_history
            and self.merge_queue.merge_method == "MERGE"
        ):
            # A ruleset that demands linear history and a queue that creates merge commits
            # is a configuration that cannot succeed. Refusing at load costs one error
            # once; allowing it costs a failed merge for every pull request queued.
            raise ValueError(
                "rulesets.merge_queue.merge_method MERGE conflicts with "
                "require_linear_history; use SQUASH or REBASE"
            )
        if self.allow_force_pushes:
            raise ValueError("rulesets: allow_force_pushes must not be true for a permanent branch")
        if self.allow_deletions:
            raise ValueError("rulesets: allow_deletions must not be true for a permanent branch")
        InfrastructureGhConfig._unique_nonempty("rulesets.required_checks", self.required_checks)
        InfrastructureGhConfig._unique_nonempty("rulesets.bypass_actors", self.bypass_actors)
        if not 0 <= self.required_approvals <= 6:
            raise ValueError("rulesets.required_approvals must be between 0 and 6")
        for actor in self.bypass_actors:
            actor_type, sep, actor_id = actor.partition(":")
            actor_type = actor_type.strip()
            if actor_type in InfrastructureGhConfig.IDLESS_BYPASS_ACTOR_TYPES:
                if sep:
                    raise ValueError(
                        f"rulesets.bypass_actors: {actor_type} takes no id, got {actor!r}"
                    )
                continue
            if not sep or not actor_type or not actor_id.strip().isdigit():
                raise ValueError(f"rulesets.bypass_actors entry is malformed: {actor!r}")
