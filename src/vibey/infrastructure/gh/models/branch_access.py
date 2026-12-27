# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BranchAccess:
    """What the identity a forge adapter speaks as may do to one branch (#134, agency).

    `can_merge`: whether it holds the permission to merge a change request into `branch`.
    `rules_apply`: whether protection rules (GitHub rulesets, Forgejo branch protection)
    govern `branch`. `can_bypass`: whether it may bypass every rule that applies. Each is
    `None` when the forge does not say, which is never read as either answer (10.f).
    `can_push`: whether it may push to the repository, which building on a new branch needs.
    `basis` is one sentence naming what the forge's answer rested on.
    """

    branch: str
    can_merge: bool | None
    rules_apply: bool | None
    can_bypass: bool | None
    basis: str
    can_push: bool | None = None
