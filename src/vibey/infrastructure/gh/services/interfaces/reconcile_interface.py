# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Reconcile` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.branch_facts import BranchFacts
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.decision_interface import DecisionInterface
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class ReconcileInterface(Protocol):
    @staticmethod
    def permanent_branches(cfg: GhConfig) -> set[str]:
        """Configured names plus the literal defaults, denied independently as defence."""
        ...

    @staticmethod
    def deletable(branch: str, cfg: GhConfig, *, fork: bool = ...) -> bool:
        """Whether this ref may ever be deleted. Permanent branches never qualify."""
        ...

    @staticmethod
    def rebasable(branch: str, cfg: GhConfig, *, fork: bool = ...) -> bool:
        """Whether this ref may ever be force-updated by reconciliation."""
        ...

    @staticmethod
    def automation_owned(branch: str, cfg: GhConfig) -> bool: ...

    @staticmethod
    def decide(facts: BranchFacts, cfg: GhConfig) -> DecisionInterface:
        """Classify one open pull request without touching GitHub or Git."""
        ...

    @staticmethod
    def unique_commits(cfg: GhConfig, branch: str) -> int:
        """Commits on `branch` whose patch is not already on the integration branch."""
        ...

    @staticmethod
    def is_behind(cfg: GhConfig, branch: str) -> bool:
        """Whether the integration tip is missing from this branch."""
        ...

    @staticmethod
    def merge_forward(cfg: GhConfig, branch: str) -> tuple[bool, str]:
        """Merge the integration branch into `branch` locally and publish the result."""
        ...

    @staticmethod
    def update_branch(
        cfg: GhConfig, number: int, *, forge: ForgeAdapterInterface | None = ...
    ) -> tuple[bool, str]:
        """Merge the base forward using the forge's own update-branch operation."""
        ...

    @staticmethod
    def open_pull_requests(
        cfg: GhConfig, *, forge: ForgeAdapterInterface | None = ...
    ) -> list[BranchFacts]: ...

    @staticmethod
    def measure(cfg: GhConfig, facts: BranchFacts) -> BranchFacts:
        """Fill in the patch-identity count for a branch worth measuring."""
        ...

    @staticmethod
    def rebase_branch(cfg: GhConfig, branch: str) -> tuple[bool, str]:
        """Replay a branch onto the current integration tip, dropping duplicated commits."""
        ...

    @staticmethod
    def close_pull_request(
        cfg: GhConfig, decision: DecisionInterface, *, forge: ForgeAdapterInterface | None = ...
    ) -> None: ...

    @staticmethod
    def notify(
        cfg: GhConfig, decision: DecisionInterface, *, forge: ForgeAdapterInterface | None = ...
    ) -> None:
        """Tell a contributor why their branch suddenly conflicts, without touching it."""
        ...

    @staticmethod
    def delete_branch(
        cfg: GhConfig, branch: str, *, fork: bool = ..., forge: ForgeAdapterInterface | None = ...
    ) -> bool:
        """Delete one topic branch. Refuses every permanent, fork, or unsafe ref by name."""
        ...

    @staticmethod
    def reconcile(
        cfg: GhConfig, *, dry_run: bool = ..., forge: ForgeAdapterInterface | None = ...
    ) -> list[dict[str, Any]]:
        """Decide and, unless `dry_run`, apply an action for every open pull request."""
        ...
