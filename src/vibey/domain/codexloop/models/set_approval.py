# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy


@dataclass(frozen=True, slots=True)
class SetApproval:
    policy: ApprovalPolicy

    def to_dict(self) -> dict[str, object]:
        return {"kind": "set_approval", "policy": self.policy.value}
