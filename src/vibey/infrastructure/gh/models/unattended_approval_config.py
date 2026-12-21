# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.approval_lane_config import ApprovalLaneConfig


@dataclass(frozen=True)
class UnattendedApprovalConfig:
    """The operator's grant to a delegated approver (sub-doctrine 12.f, ADR-0049).

    12.f puts the judgement here rather than in the approver: an operator fixes what may be
    approved and what never may, once, and the approver applies a standard it did not choose
    and cannot alter. This dataclass is that standard as the repository declares it -- the
    DECLARED half of the grant (12.c). The live half is the repository variable
    `switch_variable` names (`VIBEY_UNATTENDED_APPROVAL` by default), whose value is
    deliberately not here: withdrawal must need no merge. `live_switch_required` decides
    whether that variable must also say "on", or only has the power to withdraw. `vibey-gh approve-check`
    (`vibey.infrastructure.gh.services.approval_check`) is what reads both halves.

    Defaults refuse. `enabled` is False and `branches` and `authors` are empty, so a
    repository that has merely upgraded vibey-gh has granted nothing -- absence of a grant is
    refusal, never permission, and a default that approved anything would make the upgrade
    itself a grant.
    """

    enabled: bool = False
    # Branch globs a delegated approver may act on. Empty means none, which is why
    # `enabled = true` with no branches is rejected below rather than silently doing nothing.
    branches: tuple[str, ...] = ()
    # Forge logins whose pull requests a delegated approver may act on. `branches` bounds
    # WHERE a change may land; this bounds WHOSE change may be approved there, and the two
    # are not the same bound -- a lane glob says nothing about who pushed to it. An entry may
    # be `CODEOWNERS_SENTINEL`, expanded by `expand_authors` below. Empty means nobody, which
    # is why `enabled = true` with no authors is rejected rather than quietly meaning anyone.
    authors: tuple[str, ...] = ()
    # Paths that no delegated approval may ever touch. A change touching one is refused
    # WHOLE: an approver does not approve the safe subset of a pull request.
    forbidden_paths: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_APPROVAL_FORBIDDEN
    # A delegated approval is added to the deterministic gates and never substituted for one.
    # Configurable because an adopter may gate differently, but off is a decision to state,
    # not a default to inherit.
    require_all_gates: bool = True
    # The LIVE half of the grant: the repository variable `vibey-gh approve-check` reads on
    # every check, and the exact value it must hold. The variable's VALUE is deliberately not
    # a key -- withdrawal must need no merge -- but which variable, and what "on" is spelled
    # as, are facts about the repository and are declared here rather than compiled in
    # (12.h). Anything but exactly `switch_value`, including a variable nobody can read, is
    # refusal.
    switch_variable: str = "VIBEY_UNATTENDED_APPROVAL"
    switch_value: str = "on"
    # Which half turns the grant on. True (the default, refusing): the variable must read
    # exactly `switch_value`, so granting takes both a reviewed merge and a variable. False:
    # `enabled = true` here grants, reviewed in the pull request that set it (12.f: "granting
    # is deliberate, declared and reviewed"), and the variable becomes withdrawal only --
    # unset or `switch_value` leaves the grant standing, anything else withdraws it at once,
    # with no merge (12.f: "withdrawal is immediate and unilateral"). Unreadable still refuses.
    live_switch_required: bool = True
    # Lanes an approver may also vouch for (see `ApprovalLaneConfig`). Empty is the old grant.
    lanes: tuple[ApprovalLaneConfig, ...] = ()

    def __post_init__(self) -> None:
        # The switch is validated whether or not the grant is on: a switch that could never
        # be set is wrong the day somebody turns the grant on, and that is the worst day to
        # find out. Everything below the early return binds only an enabled grant.
        if not InfrastructureGhConfig.SECRET_NAME_PATTERN.fullmatch(self.switch_variable):
            raise ValueError(
                "unattended_approval.switch_variable must be a repository variable name "
                "(letters, digits and underscores, not starting with a digit) -- a switch "
                "nobody can set is a grant nobody can withdraw"
            )
        if not self.switch_value or self.switch_value != self.switch_value.strip():
            raise ValueError(
                "unattended_approval.switch_value must be non-empty with no surrounding "
                "whitespace -- it is compared exactly, and whitespace nobody can see is a "
                "value nobody can match"
            )
        # Exactly a bool: this key decides whether a second, live consent is needed, and a
        # value that merely reads false (0, "", an empty list) must not quietly drop it.
        if not isinstance(self.live_switch_required, bool):
            raise TypeError(
                "unattended_approval.live_switch_required must be true or false -- it decides "
                "whether the repository variable must also say the grant is on"
            )
        if not self.enabled:
            return
        InfrastructureGhConfig._unique_nonempty("unattended_approval.branches", self.branches)
        InfrastructureGhConfig._unique_nonempty("unattended_approval.authors", self.authors)
        InfrastructureGhConfig._unique_nonempty(
            "unattended_approval.forbidden_paths", self.forbidden_paths
        )
        if not self.branches:
            raise ValueError(
                "unattended_approval.branches must not be empty when enabled -- "
                "an approver with no branch to act on is a grant that says nothing"
            )
        if not self.authors:
            raise ValueError(
                "unattended_approval.authors must not be empty when enabled -- "
                "a grant that names nobody authorises nobody, and the absence of a grant "
                "is refusal and never permission (12.f)"
            )
        if not self.forbidden_paths:
            raise ValueError(
                "unattended_approval.forbidden_paths must not be empty when enabled -- "
                "it is the bound, and a grant with no bound is not a grant"
            )
        if ".vibey-gh.toml" not in self.forbidden_paths:
            raise ValueError(
                "unattended_approval.forbidden_paths must contain '.vibey-gh.toml' -- "
                "12.f: an approver may never approve a change to its own grant"
            )
