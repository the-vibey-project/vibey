# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Promote` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.promotion_interface import PromotionInterface


@runtime_checkable
class PromoteInterface(Protocol):
    @staticmethod
    def open_pull_request(cfg: GhConfig) -> int | None:
        """The open promotion pull request, if there already is one."""
        ...

    @staticmethod
    def create_pull_request(cfg: GhConfig, body: str) -> int | None:
        """Open the promotion pull request, titled by the one spelling an edit also uses."""
        ...

    @staticmethod
    def checks_pass(cfg: GhConfig, number: int) -> bool:
        """Block until the checks settle. `--watch` exits non-zero if any of them fail."""
        ...

    @staticmethod
    def merge(
        cfg: GhConfig, number: int, method: str = ..., admin_fallback: bool = ...
    ) -> tuple[bool, bool, str]:
        """(merged, bypassed, error). A plain merge, and by default nothing else: a ruleset's approving-review requirement refuses it, and that refusal is the gate working. Only with `admin_fallback` -- `vibey-gh promote --wait --admin-fallback`, a person's choice for one run and never a configuration default (vibey ADR-0053, sub-doctrine 12.d) -- is it retried with `--admin`. `error` is GitHub's own reason, "" on success."""
        ...

    @staticmethod
    def promote(
        cfg: GhConfig | None = ...,
        *,
        dry_run: bool = ...,
        method: str = ...,
        wait: bool = ...,
        admin_fallback: bool = ...,
    ) -> PromotionInterface:
        """Promote the integration branch, opening a pull request or refreshing the open one."""
        ...
