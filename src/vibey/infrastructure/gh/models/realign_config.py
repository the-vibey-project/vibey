# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RealignConfig:
    """What happens to open topic branches when realign rewrites the integration branch.

    Realign replaces commits with rewritten copies, which strands any branch cut from one
    of them. These keys decide how much the automation may do about that on its own —
    rewriting and deleting branches is exactly the kind of thing an adopting repository
    should be able to switch off without editing code.
    """

    reconcile_branches: bool = True
    automation_prefixes: tuple[str, ...] = ("vibey-gh/",)
    close_duplicates: bool = True
    delete_duplicate_branches: bool = True
    notify_contributor_branches: bool = True

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty(
            "realign.automation_prefixes", self.automation_prefixes
        )
        if self.reconcile_branches and not self.automation_prefixes:
            raise ValueError("realign.automation_prefixes must not be empty when reconciling")
        if any(
            prefix.startswith(("-", "/")) or ":" in prefix or ".." in prefix
            for prefix in self.automation_prefixes
        ):
            raise ValueError("realign.automation_prefixes entries must be safe ref prefixes")
