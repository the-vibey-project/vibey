# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.approval_tier_config import ApprovalTierConfig


@dataclass(frozen=True)
class ApprovalLaneConfig:
    """One automation lane whose pull requests a delegated approver may vouch for (12.f).

    The general grant approves a READY pull request by an admitted author. A lane is how the
    operator also admits a DRAFT that an automated run opened, and only inside a bound the
    lane declares: the head branch it opens, and a hierarchy of path tiers. Each changed file
    belongs to the FIRST tier whose paths match it, so tiers are declared most sensitive
    first, and a file in no tier refuses the whole pull request. Every tier a pull request
    touches applies its own demands. A lane never replaces a gate: author, forbidden paths,
    green gates and the approving account's independence are all still required.

    Defaults refuse: a lane with no tiers admits nothing and is rejected.
    """

    name: str
    # Glob over the pull request's head branch. A lane's pull requests are the ones it names.
    branch: str
    tiers: tuple[ApprovalTierConfig, ...]
    # Whether the approver may approve a draft that matches this lane. False keeps the lane a
    # pure path bound on pull requests the general grant already reaches.
    accept_draft: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.branch:
            raise ValueError("an approval lane needs a name and a branch glob")
        if not self.tiers:
            raise ValueError(
                f"unattended_approval lane {self.name!r} must declare tiers -- a lane that "
                "bounds nothing would admit everything"
            )
        if not isinstance(self.accept_draft, bool):
            raise TypeError(f"lane {self.name!r} accept_draft must be true or false")
