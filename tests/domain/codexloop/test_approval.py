# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Approval policy × sandbox mode matrix, including the security-drift guard."""

from __future__ import annotations

import pytest

from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.services.approval import Approval


def test_default_pair_is_exactly_never_workspace_write() -> None:
    assert Approval.DEFAULT_APPROVAL is ApprovalPolicy.NEVER
    assert Approval.DEFAULT_SANDBOX is SandboxMode.WORKSPACE_WRITE
    assert Approval.DEFAULT_APPROVAL.value == "never"
    assert Approval.DEFAULT_SANDBOX.value == "workspace-write"
    Approval.validate(Approval.DEFAULT_APPROVAL, Approval.DEFAULT_SANDBOX)


def test_never_workspace_write_is_valid() -> None:
    assert Approval.validate(ApprovalPolicy.NEVER, SandboxMode.WORKSPACE_WRITE) is None


def test_enum_values_are_codex_cli_strings() -> None:
    assert {p.value for p in ApprovalPolicy} == {
        "never",
        "on-request",
        "on-failure",
        "untrusted",
    }
    assert {s.value for s in SandboxMode} == {
        "read-only",
        "workspace-write",
        "danger-full-access",
    }


@pytest.mark.parametrize("policy", list(ApprovalPolicy))
@pytest.mark.parametrize("sandbox", [SandboxMode.READ_ONLY, SandboxMode.WORKSPACE_WRITE])
def test_non_dangerous_sandbox_is_valid_for_every_policy(
    policy: ApprovalPolicy, sandbox: SandboxMode
) -> None:
    assert Approval.validate(policy, sandbox) is None


@pytest.mark.parametrize("policy", list(ApprovalPolicy))
def test_danger_full_access_requires_explicit_allow_dangerous(policy: ApprovalPolicy) -> None:
    with pytest.raises(ConfigurationError):
        Approval.validate(policy, SandboxMode.DANGER_FULL_ACCESS)
    with pytest.raises(ConfigurationError):
        Approval.validate(policy, SandboxMode.DANGER_FULL_ACCESS, allow_dangerous=False)
    Approval.validate(policy, SandboxMode.DANGER_FULL_ACCESS, allow_dangerous=True)
