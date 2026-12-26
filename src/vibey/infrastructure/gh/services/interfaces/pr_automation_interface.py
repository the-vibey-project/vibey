# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PrAutomation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.automation_state import AutomationState
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.models.pr_automation_evaluation import PrAutomationEvaluation
    from vibey.infrastructure.gh.models.scan_workflow_report import ScanWorkflowReport
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class PrAutomationInterface(Protocol):
    @classmethod
    def own_checks(cls) -> frozenset[str]: ...

    @staticmethod
    def check_scan_workflows(cfg: GhConfig) -> ScanWorkflowReport:
        """Every `pr_automation.scan_workflows` entry must be able to fire for a pull request."""
        ...

    @staticmethod
    def newest_per_name(rollup: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        """One entry per check name: the most recently started run of it."""
        ...

    @staticmethod
    def parse_state(comments: Sequence[dict[str, Any] | str]) -> AutomationState | None:
        """Return the newest valid state marker, ignoring ordinary or malformed comments."""
        ...

    @staticmethod
    def state_body(state: AutomationState, summary: str) -> str: ...

    @staticmethod
    def repair_refspec(branch: str) -> str:
        """Build an update-only refspec; deletion refspecs have an empty source before `:`."""
        ...

    @staticmethod
    def lineage_for(stored: AutomationState | None, head: str) -> AutomationState:
        """The state that applies to `head`, starting a new lineage when it has moved on."""
        ...

    @staticmethod
    def evaluate(
        pr: dict[str, Any],
        cfg: GhConfig,
        *,
        expected_sha: str,
        stored: AutomationState | None = ...,
    ) -> PrAutomationEvaluation:
        """Classify one exact PR head without mutating GitHub."""
        ...

    @staticmethod
    def fetch_pr(number: int, *, forge: ForgeAdapterInterface | None = ...) -> dict[str, Any]: ...

    @staticmethod
    def evaluate_pr(
        number: int, head_sha: str, cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> PrAutomationEvaluation: ...

    @staticmethod
    def ready_draft(
        number: int, head_sha: str, cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> dict[str, Any]:
        """Promote one exact, green draft head; every unstable condition is a no-op."""
        ...

    @staticmethod
    def updated_state(
        pr: dict[str, Any], payload: dict[str, Any], *, kind: str
    ) -> AutomationState: ...

    @staticmethod
    def upsert_state(
        number: int,
        state: AutomationState,
        summary: str,
        comments: list[dict[str, Any]],
        *,
        forge: ForgeAdapterInterface | None = ...,
    ) -> None: ...

    @staticmethod
    def record(
        number: int,
        payload: dict[str, Any],
        kind: str,
        *,
        forge: ForgeAdapterInterface | None = ...,
    ) -> AutomationState: ...

    @classmethod
    def repair_budget(cls, number: int, cfg: GhConfig) -> dict[str, Any]:
        """How many of the bounded repair attempts this pull request's lineage has left."""
        ...

    @staticmethod
    def exhausted_pull_requests(
        cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> list[int]:
        """Every open pull request whose repair budget is spent."""
        ...

    @staticmethod
    def self_heal(
        number: int, cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> dict[str, Any]:
        """Give an exhausted pull request one more bounded round of repair."""
        ...

    @staticmethod
    def ensure_labels(*, forge: ForgeAdapterInterface | None = ...) -> None: ...

    @staticmethod
    def mirror_fork(number: int, cfg: GhConfig) -> dict[str, Any]:
        """Mirror an exact fork head and open a repository-owned replacement PR."""
        ...
