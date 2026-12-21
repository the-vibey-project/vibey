# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


@dataclass(frozen=True)
class IssueAutomationConfig:
    """Policy for autonomously proposing a solution to a published issue.

    Issue text is contributor-controlled, so the defaults are deliberately closed for
    anyone outside the trusted set: an outside issue is solved only after a maintainer
    applies `required_label`. Everything a consuming repository could reasonably want to
    change — the model, the budget, the branch namespace, the base branch, which labels
    opt in or out, and whether a pull request is opened at all — is configuration rather
    than a code change, because this ships to repositories the author never sees.
    """

    enabled: bool = True
    model: str = "claude-sonnet-5"
    max_attempts: int = 2
    max_turns: int = 200
    branch_prefix: str = "vibey-gh/issue"
    base_branch: str = ""
    solve_untrusted_authors: bool = False
    required_label: str = InfrastructureGhConfig.SOLVE_LABEL
    trigger_labels: tuple[str, ...] = ()
    ignored_labels: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_IGNORED_ISSUE_LABELS
    open_pull_request: bool = True
    draft_pull_request: bool = True
    retain_schedule_backstop: bool = True
    # Post a bounded local-model triage comment when the paid solve produced nothing —
    # the issue path's counterpart to [pr_automation.fallback], sharing its runner, model
    # and limits. On by default per sub-doctrine 8.a (#277): the sovereign path is the
    # preference, not the opt-in. A repository with no runner loses nothing, because the
    # job is scheduled only while the sovereign heartbeat is fresh, not on this flag alone.
    fallback_enabled: bool = True

    def __post_init__(self) -> None:
        InfrastructureGhConfig._unique_nonempty(
            "issue_automation.trigger_labels", self.trigger_labels
        )
        InfrastructureGhConfig._unique_nonempty(
            "issue_automation.ignored_labels", self.ignored_labels
        )
        if not 1 <= self.max_attempts <= 10:
            raise ValueError("issue_automation.max_attempts must be between 1 and 10")
        if not 1 <= self.max_turns <= 1000:
            raise ValueError("issue_automation.max_turns must be between 1 and 1000")
        if not self.model.strip():
            raise ValueError("issue_automation.model must not be empty")
        prefix = self.branch_prefix
        if not prefix.strip() or any(char.isspace() for char in prefix):
            raise ValueError("issue_automation.branch_prefix must be non-empty and unspaced")
        if prefix.startswith(("-", "/")) or prefix.endswith("/") or ":" in prefix or ".." in prefix:
            raise ValueError(f"issue_automation.branch_prefix is unsafe: {prefix!r}")
        if any(char.isspace() for char in self.required_label):
            raise ValueError("issue_automation.required_label must contain no whitespace")
