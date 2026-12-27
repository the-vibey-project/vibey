# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Diff` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class DiffInterface(Protocol):
    @staticmethod
    def ruleset_name(branch: str) -> str:
        """The name this automation looks for and creates. Stable across a branch rename in `[branches]`, because it is derived from the resolved branch, not the config key."""
        ...

    @staticmethod
    def desired_rules(policy: Any) -> list[dict[str, Any]]:
        """The rule list one ruleset should declare, built from policy alone."""
        ...

    @staticmethod
    def bypass_actor_payload(bypass_actors: tuple[str, ...]) -> list[dict[str, Any]]:
        """`"RepositoryRole:5"` becomes the actor object the rulesets API expects."""
        ...

    @staticmethod
    def build_ruleset(branch: str, policy: Any) -> dict[str, Any]:
        """The complete desired ruleset payload for one branch, ready to `POST` or `PUT`."""
        ...

    @staticmethod
    def rule_matches(existing: dict[str, Any] | None, desired: dict[str, Any]) -> bool:
        """Whether a fetched rule already says everything `desired` declares."""
        ...

    @staticmethod
    def diff_ruleset(
        desired: dict[str, Any], existing: dict[str, Any] | None, absent: tuple[str, ...] = ...
    ) -> DiffInterface:
        """Compare `desired` against a fetched ruleset without ever discarding an unmentioned rule: `payload` always carries every rule `existing` had that `desired` did not -- except one whose type is in `absent`, which the declaration says must not exist."""
        ...

    @staticmethod
    def fetch_ruleset(
        name: str, branch: str, *, forge: ForgeAdapterInterface | None = ...
    ) -> dict[str, Any] | None:
        """The named ruleset, fully populated with its rules — or `None` if none exists yet."""
        ...

    @staticmethod
    def create_ruleset(
        payload: dict[str, Any], *, forge: ForgeAdapterInterface | None = ...
    ) -> None: ...

    @staticmethod
    def update_ruleset(
        ruleset_id: int | str,
        payload: dict[str, Any],
        *,
        forge: ForgeAdapterInterface | None = ...,
    ) -> None: ...

    @staticmethod
    def reconcile_one(
        branch: str,
        policy: Any,
        *,
        dry_run: bool = ...,
        forge: ForgeAdapterInterface | None = ...,
    ) -> dict[str, Any]:
        """Decide and, unless `dry_run`, apply the outcome for one branch's ruleset."""
        ...

    @staticmethod
    def reconcile(
        cfg: GhConfig, *, dry_run: bool = ..., forge: ForgeAdapterInterface | None = ...
    ) -> list[dict[str, Any]]:
        """Reconcile every configured ruleset. Empty when `[rulesets].enabled` is false."""
        ...
