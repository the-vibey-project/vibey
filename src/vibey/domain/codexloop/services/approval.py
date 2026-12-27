# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.services.interfaces.approval_interface import ApprovalInterface


class Approval(ApprovalInterface):
    """Approval policy × sandbox mode. Defaults never wait and stay in-workspace."""

    DEFAULT_APPROVAL = ApprovalPolicy.NEVER

    DEFAULT_SANDBOX = SandboxMode.WORKSPACE_WRITE

    @staticmethod
    def validate(
        policy: ApprovalPolicy,
        sandbox: SandboxMode,
        *,
        allow_dangerous: bool = False,
    ) -> None:
        """Raise unless ``danger-full-access`` is paired with ``allow_dangerous=True``."""
        if sandbox is SandboxMode.DANGER_FULL_ACCESS and not allow_dangerous:
            raise ConfigurationError(
                f"sandbox mode {sandbox.value} requires allow_dangerous=True"
                f" (approval_policy={policy.value})"
            )
