# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Approval` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
    from vibey.domain.codexloop.models.sandbox_mode import SandboxMode


@runtime_checkable
class ApprovalInterface(Protocol):
    @staticmethod
    def validate(
        policy: ApprovalPolicy, sandbox: SandboxMode, *, allow_dangerous: bool = ...
    ) -> None:
        """Raise unless ``danger-full-access`` is paired with ``allow_dangerous=True``."""
        ...
