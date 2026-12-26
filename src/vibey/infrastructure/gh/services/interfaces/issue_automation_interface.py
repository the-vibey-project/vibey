# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `IssueAutomation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.models.issue_automation_evaluation import IssueAutomationEvaluation
    from vibey.infrastructure.gh.models.issue_state import IssueState
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class IssueAutomationInterface(Protocol):
    @staticmethod
    def sanitize(text: str, *, limit: int = ...) -> str:
        """Collapse contributor-controlled text to a bounded single line."""
        ...

    @staticmethod
    def slug(title: str) -> str:
        """A branch-safe fragment of an issue title, or a stable fallback when it has none."""
        ...

    @staticmethod
    def fingerprint(issue: dict[str, Any]) -> str:
        """Identify the *content* of an issue, so an edit starts a new attempt lineage."""
        ...

    @staticmethod
    def branch_name(number: int, title: str, digest: str, cfg: GhConfig) -> str:
        """`<prefix>/<number>-<digest>-<slug>` — namespaced, content-pinned, and readable."""
        ...

    @staticmethod
    def solution_refspec(branch: str) -> str:
        """Build an update-only refspec; deletion refspecs have an empty source before `:`."""
        ...

    @staticmethod
    def parse_state(comments: Sequence[dict[str, Any] | str]) -> IssueState | None:
        """Return the newest valid state marker, ignoring ordinary or malformed comments."""
        ...

    @staticmethod
    def state_body(state: IssueState, summary: str) -> str: ...

    @staticmethod
    def evaluate(
        issue: dict[str, Any], cfg: GhConfig, *, stored: IssueState | None = ...
    ) -> IssueAutomationEvaluation:
        """Classify one issue without mutating GitHub."""
        ...

    @staticmethod
    def fetch_issue(
        number: int, *, forge: ForgeAdapterInterface | None = ...
    ) -> dict[str, Any]: ...

    @staticmethod
    def evaluate_issue(
        number: int, cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> IssueAutomationEvaluation: ...

    @staticmethod
    def context(issue: dict[str, Any], *, max_bytes: int = ...) -> str:
        """Render one issue as a bounded, explicitly untrusted briefing document."""
        ...

    @staticmethod
    def updated_state(issue: dict[str, Any], payload: dict[str, Any]) -> IssueState:
        """Fold one recorded solution attempt into the issue's durable state."""
        ...

    @staticmethod
    def upsert_state(
        number: int,
        state: IssueState,
        summary: str,
        comments: list[dict[str, Any]],
        *,
        forge: ForgeAdapterInterface | None = ...,
    ) -> None: ...

    @staticmethod
    def record(
        number: int, payload: dict[str, Any], *, forge: ForgeAdapterInterface | None = ...
    ) -> IssueState: ...

    @staticmethod
    def ensure_labels(*, forge: ForgeAdapterInterface | None = ...) -> None: ...

    @staticmethod
    def eligible_issues(
        cfg: GhConfig, *, limit: int = ..., forge: ForgeAdapterInterface | None = ...
    ) -> list[IssueAutomationEvaluation]:
        """Every open issue a recovery sweep should dispatch, evaluated without mutation."""
        ...
