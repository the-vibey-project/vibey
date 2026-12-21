# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.pr_af_verdict import PrAfVerdict


@runtime_checkable
class PrAfClientInterface(Protocol):
    """Dispatch one exact-head review and wait for its result."""

    def review(
        self,
        pr_url: str,
        *,
        depth: str,
        dry_run: bool,
        max_cost_usd: float,
        max_duration_seconds: int,
    ) -> PrAfVerdict:
        """Run pr-af against `pr_url`, returning its verdict or the reason there is none."""
        ...
